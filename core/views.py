import json
import logging
import time

from django.conf import settings
from django.contrib.staticfiles import finders
from django.db import connection, transaction
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from rest_framework import filters, mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_handler

from core.models import PrintJob, Product, Template
from core.serializers import PrintJobSerializer, PrintSerializer, ProductSerializer, TemplateSerializer
from core.services import pdf, render
from core.tasks import build_document, load_items, render_print_job

log = logging.getLogger("core")


def flatten(detail, prefix=""):
    if isinstance(detail, dict):
        return [e for k, v in detail.items() for e in flatten(v, f"{prefix}{k}: " if k != "errors" else prefix)]
    if isinstance(detail, list):
        return [e for v in detail for e in flatten(v, prefix)]
    return [f"{prefix}{detail}"]


def exception_handler(exc, ctx):
    # все 400 в одном формате {"errors": [...]}
    resp = drf_handler(exc, ctx)
    if resp is not None and isinstance(exc, ValidationError):
        resp.data = {"errors": flatten(resp.data)}
    return resp


def html_response(html):
    return HttpResponse(html, content_type="text/html; charset=utf-8")


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.all()
    serializer_class = ProductSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ["name", "id"]

    @action(detail=False)
    def lookup(self, request):
        qr = request.query_params.get("qr", "").strip()
        if not qr:
            raise ValidationError({"errors": ["параметр qr обязателен"]})
        # сканер может вернуть ссылку без завершающего слеша
        p = get_object_or_404(Product, qr_data__in=[qr, qr.rstrip("/"), qr.rstrip("/") + "/"])
        return Response(ProductSerializer(p).data)


class TemplateViewSet(viewsets.ModelViewSet):
    queryset = Template.objects.all()
    serializer_class = TemplateSerializer
    lookup_field = "slug"

    def create(self, request, *args, **kwargs):
        ser = TemplateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if Template.objects.filter(slug=ser.validated_data["slug"]).exists():
            return Response({"errors": [f"шаблон {ser.validated_data['slug']} уже есть"]}, status.HTTP_409_CONFLICT)
        t = ser.save()
        return Response(TemplateSerializer(t).data, status.HTTP_201_CREATED)

    def update(self, request, *args, partial=False, **kwargs):
        t = self.get_object()
        data = {**t.data, **request.data} if partial else dict(request.data)
        data["slug"] = t.slug  # slug неизменяемый, он в URL и в истории заданий
        ser = TemplateSerializer(t, data=data)
        ser.is_valid(raise_exception=True)
        return Response(TemplateSerializer(ser.save()).data)

    @action(detail=False, methods=["post"], url_path="import", parser_classes=[MultiPartParser])
    def import_file(self, request):
        f = request.FILES.get("file")
        if f is None:
            raise ValidationError({"errors": ["нужен файл в поле file"]})
        try:
            data = json.loads(f.read().decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            raise ValidationError({"errors": [f"{f.name}: не JSON ({e})"]})
        old = Template.objects.filter(slug=data.get("slug") if isinstance(data, dict) else None).first()
        ser = TemplateSerializer(old, data=data)
        ser.is_valid(raise_exception=True)
        t = ser.save()
        return Response(TemplateSerializer(t).data, status.HTTP_200_OK if old else status.HTTP_201_CREATED)

    @action(detail=True)
    def preview(self, request, slug=None):
        t = self.get_object()
        pid = request.query_params.get("product")
        p = get_object_or_404(Product, pk=pid) if pid else Product.objects.first()
        if p is None:
            raise ValidationError({"errors": ["нет товаров, запустите manage.py seed"]})
        tag = render.render_tag_html(t.as_dict(), p.data)
        return html_response(f'<!doctype html><html><head><meta charset="utf-8"></head><body style="margin:0">{tag}</body></html>')


def prepare(request, limit):
    """Общая часть /api/print/, /api/print/preview/ и /api/print-jobs/."""
    ser = PrintSerializer(data=request.data)
    ser.is_valid(raise_exception=True)
    req = ser.validated_data
    total = sum(i["copies"] for i in req["items"])
    if total > limit:
        return None, None, None, Response(
            {"errors": [f"слишком много ценников: {total}, лимит {limit}"]}, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
    t = get_object_or_404(Template, slug=req["template"])
    return req, t, load_items(req["items"]), None


def build_or_400(tpl, items, req):
    try:
        return build_document(tpl, items, req), None
    except ValueError as e:
        return None, Response({"errors": [str(e)]}, status.HTTP_400_BAD_REQUEST)


@api_view(["POST"])
def print_pdf(request):
    start = time.monotonic()
    req, t, items, err = prepare(request, settings.PRINT_SYNC_LIMIT)
    if err:
        return err
    built, err = build_or_400(t.as_dict(), items, req)
    if err:
        return err
    html, pages, tags = built
    data = pdf.html_to_pdf(html)
    ms = int((time.monotonic() - start) * 1000)
    log.info("print template=%s v%s tags=%s pages=%s duration_ms=%s", t.slug, t.version, tags, pages, ms)
    resp = HttpResponse(data, content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{t.slug}.pdf"'
    resp["X-Pages"], resp["X-Tags"], resp["X-Duration-Ms"] = pages, tags, ms
    return resp


@api_view(["POST"])
def print_preview(request):
    req, t, items, err = prepare(request, settings.PRINT_SYNC_LIMIT)
    if err:
        return err
    built, err = build_or_400(t.as_dict(), items, req)
    return err or html_response(built[0])


class PrintJobViewSet(mixins.CreateModelMixin, mixins.RetrieveModelMixin, mixins.ListModelMixin,
                      viewsets.GenericViewSet):
    queryset = PrintJob.objects.select_related("template")
    serializer_class = PrintJobSerializer
    filterset_fields = ["status"]

    def create(self, request, *args, **kwargs):
        req, t, items, err = prepare(request, settings.PRINT_JOB_LIMIT)
        if err:
            return err
        tpl = t.as_dict()
        job = PrintJob.objects.create(
            template=t, template_version=t.version, tags=sum(c for _, c in items),
            request={**req, "_template": tpl, "_items": items},
        )
        transaction.on_commit(lambda: render_print_job.delay(str(job.id)))
        return Response({"id": str(job.id), "status": job.status}, status.HTTP_202_ACCEPTED,
                        headers={"Location": f"/api/print-jobs/{job.id}/"})

    @action(detail=True)
    def download(self, request, pk=None):
        job = self.get_object()
        if job.status != PrintJob.Status.DONE:
            return Response({"errors": [f"задание в статусе {job.status}"]}, status.HTTP_409_CONFLICT)
        return FileResponse(job.file.open("rb"), content_type="application/pdf", filename=f"{job.id}.pdf")


def healthz(request):
    res, ok = {}, True
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
        res["db"] = "ok"
    except Exception:
        log.exception("healthz: db")
        res["db"], ok = "error", False
    if settings.REDIS_URL:
        import redis

        try:
            redis.Redis.from_url(settings.REDIS_URL, socket_timeout=1, socket_connect_timeout=1).ping()
            res["redis"] = "ok"
        except Exception:
            log.exception("healthz: redis")
            res["redis"], ok = "error", False
    else:
        res["redis"] = "skipped"
    return JsonResponse(res, status=200 if ok else 503)


def service_worker(request):
    # sw.js лежит в static, но scope ему нужен /m/
    path = finders.find("mobile/sw.js")
    if not path:
        raise Http404
    resp = FileResponse(open(path, "rb"), content_type="application/javascript")
    resp["Service-Worker-Allowed"] = "/m/"
    resp["Cache-Control"] = "no-cache"
    return resp
