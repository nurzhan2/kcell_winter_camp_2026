import logging
import time

from celery import shared_task
from django.core.files.base import ContentFile
from rest_framework.exceptions import NotFound

from core.models import PrintJob, Product
from core.services import layout, pdf, render, units

log = logging.getLogger("core")

PAGE_SIZES = {"A4": (210, 297)}


def load_items(items):
    """[{product, copies}] -> [(product dict, copies)], порядок как в запросе."""
    found = Product.objects.in_bulk([i["product"] for i in items])
    missing = [i["product"] for i in items if i["product"] not in found]
    if missing:
        raise NotFound({"errors": [f"товар не найден: {', '.join(missing)}"]})
    return [(found[i["product"]].data, i["copies"]) for i in items]


def build_document(tpl, items, req):
    """Возвращает (html, pages, tags). ValueError, если ценник не влезает на лист."""
    page_w, page_h = PAGE_SIZES[req["page"]]
    tags = sum(c for _, c in items)
    lay = layout.compute_layout(
        units.to_mm(tpl.get("width_mm", tpl.get("width"))),
        units.to_mm(tpl.get("height_mm", tpl.get("height"))),
        tags, page_w=page_w, page_h=page_h, margin=req["margin_mm"], gap=req["gap_mm"],
    )
    html = render.render_document_html(
        tpl, items, page=req["page"], margin=req["margin_mm"], gap=req["gap_mm"], cut_marks=req["cut_marks"],
    )
    return html, lay.pages, tags


@shared_task
def render_print_job(job_id):
    job = PrintJob.objects.get(pk=job_id)
    job.status = PrintJob.Status.RUNNING
    job.save(update_fields=["status"])
    start = time.monotonic()
    req = job.request
    try:
        # снимок шаблона и товаров сделан при постановке: перепечатка воспроизводима
        items = [(p, c) for p, c in req["_items"]]
        html, job.pages, job.tags = build_document(req["_template"], items, req)
        job.file.save(f"{job.id}.pdf", ContentFile(pdf.html_to_pdf(html)), save=False)
        job.status = PrintJob.Status.DONE
    except Exception as e:  # задание не должно зависнуть в running
        log.exception("print job %s failed", job.id)
        job.status, job.error = PrintJob.Status.FAILED, str(e)[:2000]
    job.duration_ms = int((time.monotonic() - start) * 1000)
    job.save()
    log.info("print_job id=%s status=%s tags=%s pages=%s duration_ms=%s",
             job.id, job.status, job.tags, job.pages, job.duration_ms)
