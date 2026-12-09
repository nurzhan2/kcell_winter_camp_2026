import base64
import io
import json
import tempfile
import uuid
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.test import override_settings
from rest_framework.test import APIClient, APITestCase

from core.models import PrintJob, Product, Template
from core.services.layout import Layout

TPL = {
    "slug": "test-tag", "name": "Мини QR", "width_mm": 25, "height_mm": 28,
    "elements": [{"id": "qr", "type": "qr", "x": 4, "y": 8, "w": 17, "h": 17, "bind": "qr_data"}],
}
PDF = b"%PDF-1.4 fake"


class ServiceMocks(APITestCase):
    """Сервисы пишет агент core: здесь проверяем только HTTP-слой."""

    def setUp(self):
        call_command("seed", stdout=io.StringIO())
        mocks = {
            "validation.validate_template": [],
            "units.to_mm": None,
            "layout.compute_layout": Layout(cols=7, rows=9, per_page=63, pages=1),
            "render.render_document_html": "<html>doc</html>",
            "pdf.html_to_pdf": PDF,
        }
        self.m = {}
        for name, ret in mocks.items():
            p = patch(f"core.services.{name}", return_value=ret)
            self.m[name.split(".")[1]] = p.start()
            self.addCleanup(p.stop)
        self.m["to_mm"].side_effect = float
        self.user = User.objects.create_user("editor", password="pw")
        self.client.force_login(self.user)

    def make_tpl(self, **kw):
        r = self.client.post("/api/templates/", {**TPL, **kw}, format="json")
        self.assertEqual(r.status_code, 201, r.content)
        return r.json()


class PageTests(APITestCase):
    def test_pages(self):
        for url in ["/", "/editor/", "/m/", "/api/docs/", "/api/schema/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/dashboard/").status_code, 404)

    def test_schema_documents_print(self):
        r = self.client.get("/api/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")
        paths = r.json()["paths"]
        self.assertIn("application/pdf", paths["/api/print/"]["post"]["responses"]["200"]["content"])
        self.assertIn("413", paths["/api/print-jobs/"]["post"]["responses"])
        self.assertIn("/api/products/lookup/", paths)

    def test_preview_frameable(self):
        self.assertEqual(self.client.get("/").get("X-Frame-Options"), "SAMEORIGIN")

    def test_service_worker(self):
        f = tempfile.NamedTemporaryFile("w", suffix=".js", delete=False)
        f.write("self.addEventListener('fetch', () => {})")
        f.close()
        with patch("core.views.finders.find", return_value=f.name):
            r = self.client.get("/m/sw.js")
            self.assertEqual((r["Service-Worker-Allowed"], r["Content-Type"]), ("/m/", "application/javascript"))
            r.close()
        # реальный файл mobile
        r = self.client.get("/m/sw.js")
        self.assertEqual((r.status_code, r["Service-Worker-Allowed"]), (200, "/m/"))
        r.close()
        with patch("core.views.finders.find", return_value=None):
            self.assertEqual(self.client.get("/m/sw.js").status_code, 404)

    def test_healthz(self):
        self.assertEqual(self.client.get("/healthz").json(), {"db": "ok", "redis": "skipped"})

    @override_settings(REDIS_URL="redis://127.0.0.1:1/0")
    def test_healthz_redis_down(self):
        with self.assertLogs("core", "ERROR"):
            r = self.client.get("/healthz")
        self.assertEqual((r.status_code, r.json()), (503, {"db": "ok", "redis": "error"}))

    def test_api_request_logged(self):
        with self.assertLogs("core.http", "INFO") as logs:
            self.client.get("/api/products/")
        self.assertIn("duration_ms=", logs.output[0])


class SeedTests(APITestCase):
    def test_seed_idempotent(self):
        call_command("seed", stdout=io.StringIO())
        call_command("seed", stdout=io.StringIO())
        p = Product.objects.get(id="apple-airpods-5-white")
        self.assertEqual(p.data["installment"]["months"], 12)
        self.assertTrue(p.qr_data.startswith("https://"))


class ProductTests(ServiceMocks):
    def test_list_and_search(self):
        r = self.client.get("/api/products/").json()
        self.assertEqual(r["count"], Product.objects.count())
        r = self.client.get("/api/products/", {"search": "airpods"}).json()
        self.assertEqual([p["id"] for p in r["results"]], ["apple-airpods-5-white"])

    def test_lookup_by_qr(self):
        r = self.client.get("/api/products/lookup/", {"qr": "https://activ.kz/shop/shorturl/pdf8dn/"})
        self.assertEqual(r.json()["id"], "apple-airpods-5-white")
        # без слеша на конце тоже находим
        r = self.client.get("/api/products/lookup/", {"qr": "https://activ.kz/shop/shorturl/pdf8dn"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/products/lookup/", {"qr": "https://x.kz/"}).status_code, 404)
        self.assertEqual(self.client.get("/api/products/lookup/").status_code, 400)


class TemplateTests(ServiceMocks):
    def test_crud_and_version(self):
        t = self.make_tpl()
        self.assertEqual(t["version"], 1)
        self.assertEqual(self.client.get("/api/templates/test-tag/").json()["width_mm"], 25)

        r = self.client.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json").json()
        self.assertEqual((r["version"], r["width_mm"], r["height_mm"]), (2, 30, 28))
        # тот же контент -> версия не растёт
        r = self.client.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json").json()
        self.assertEqual(r["version"], 2)

        r = self.client.put("/api/templates/test-tag/", {**TPL, "slug": "other", "name": "Новое"}, format="json").json()
        self.assertEqual((r["slug"], r["name"], r["version"]), ("test-tag", "Новое", 3))

        self.assertIn("test-tag", [t["slug"] for t in self.client.get("/api/templates/").json()["results"]])
        self.assertEqual(self.client.delete("/api/templates/test-tag/").status_code, 204)
        self.assertEqual(self.client.get("/api/templates/test-tag/").status_code, 404)

    def test_conflict(self):
        self.make_tpl()
        self.assertEqual(self.client.post("/api/templates/", TPL, format="json").status_code, 409)

    def test_invalid_template_400(self):
        self.m["validate_template"].return_value = ["qr: выходит за границы ценника"]
        r = self.client.post("/api/templates/", TPL, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json(), {"errors": ["qr: выходит за границы ценника"]})
        self.assertFalse(Template.objects.filter(slug="test-tag").exists())

    def test_bad_slug_400(self):
        r = self.client.post("/api/templates/", {**TPL, "slug": "плохой slug"}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("slug", r.json()["errors"][0])

    def test_draft_preview_does_not_save(self):
        t = self.make_tpl()
        draft = {**TPL, "slug": "test-tag", "width_mm": 40}
        r = self.client.post("/api/templates/preview/", {"template": draft, "product": "apple-airpods-5-white"},
                             format="json")
        self.assertEqual(r["Content-Type"], "text/html; charset=utf-8")
        self.assertContains(r, "<html>doc</html>")
        (tpl, items), _ = self.m["render_document_html"].call_args
        self.assertEqual((tpl["width_mm"], items[0][0]["id"]), (40, "apple-airpods-5-white"))
        self.assertEqual(Template.objects.get(slug="test-tag").version, t["version"])
        # новый черновик без slug/name тоже можно смотреть
        r = self.client.post("/api/templates/preview/", {"template": {**TPL, "slug": "", "name": None}}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Template.objects.filter(slug="draft").exists())

    def test_draft_preview_errors(self):
        self.m["validate_template"].return_value = ["элемент qr: выходит за границы ценника", "элемент #1: нет поля x",
                                                    "шаблон: нет поля width_mm"]
        r = self.client.post("/api/templates/preview/", {"template": {**TPL, "elements": TPL["elements"] + [{}]}},
                             format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json(), {"errors": ["elements[0] (qr): выходит за границы ценника",
                                               "elements[1]: нет поля x", "шаблон: нет поля width_mm"]})
        self.assertEqual(self.client.post("/api/templates/preview/", {}, format="json").json(),
                         {"errors": ["template: Обязательное поле."]})
        self.m["validate_template"].return_value = []
        r = self.client.post("/api/templates/preview/", {"template": TPL, "product": "nope"}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_reserved_slug(self):
        r = self.client.post("/api/templates/", {**TPL, "slug": "preview"}, format="json")
        self.assertEqual(r.json(), {"errors": ["slug: preview зарезервирован"]})

    def test_import(self):
        f = SimpleUploadedFile("t.json", json.dumps(TPL).encode())
        self.assertEqual(self.client.post("/api/templates/import/", {"file": f}).status_code, 201)
        f = SimpleUploadedFile("t.json", json.dumps({**TPL, "width_mm": 40}).encode())
        r = self.client.post("/api/templates/import/", {"file": f})
        self.assertEqual((r.status_code, r.json()["version"]), (200, 2))
        r = self.client.post("/api/templates/import/", {"file": SimpleUploadedFile("t.json", b"{oops")})
        self.assertEqual(r.status_code, 400)

    def test_preview(self):
        self.make_tpl()
        r = self.client.get("/api/templates/test-tag/preview/", {"product": "apple-airpods-5-white"})
        self.assertEqual(r["Content-Type"], "text/html; charset=utf-8")
        self.assertContains(r, "<html>doc</html>")
        (tpl, items), kw = self.m["render_document_html"].call_args
        self.assertEqual((tpl["version"], items[0][0]["id"], items[0][1], kw), (1, "apple-airpods-5-white", 1, {"cut_marks": False}))
        self.assertEqual(self.client.get("/api/templates/test-tag/preview/", {"product": "nope"}).status_code, 404)


class PrintTests(ServiceMocks):
    def body(self, copies=4, **kw):
        return {"template": "test-tag", "items": [{"product": "apple-airpods-5-white", "copies": copies}], **kw}

    def setUp(self):
        super().setUp()
        self.make_tpl()

    def test_print_pdf(self):
        r = self.client.post("/api/print/", self.body(), format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertEqual(r.content, PDF)
        self.assertEqual((r["X-Pages"], r["X-Tags"]), ("1", "4"))
        tpl, items = self.m["render_document_html"].call_args.args
        self.assertEqual(items[0][1], 4)
        self.assertEqual(self.m["render_document_html"].call_args.kwargs,
                         {"page": "A4", "margin": 8, "gap": 2, "cut_marks": True})

    def test_print_preview_html(self):
        r = self.client.post("/api/print/preview/", self.body(cut_marks=False), format="json")
        self.assertContains(r, "<html>doc</html>")
        self.assertFalse(self.m["render_document_html"].call_args.kwargs["cut_marks"])
        self.m["html_to_pdf"].assert_not_called()

    def test_errors(self):
        self.assertEqual(self.client.post("/api/print/", self.body(copies=201), format="json").status_code, 413)
        r = self.client.post("/api/print/", {**self.body(), "template": "nope"}, format="json")
        self.assertEqual((r.status_code, r.json()), (404, {"errors": ["шаблон не найден: nope"]}))
        r = self.client.post("/api/print/", {"template": "test-tag", "items": [{"product": "nope"}]}, format="json")
        self.assertEqual(r.status_code, 404)
        r = self.client.post("/api/print/", self.body(copies=0), format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("items: 0: copies:", r.json()["errors"][0])
        r = self.client.post("/api/print/", {**self.body(), "items": []}, format="json")
        self.assertEqual(r.json(), {"errors": ["items: Этот список не может быть пустым."]})
        self.m["compute_layout"].side_effect = ValueError("ценник больше листа")
        r = self.client.post("/api/print/", self.body(), format="json")
        self.assertEqual(r.json(), {"errors": ["ценник больше листа"]})


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class PrintJobTests(ServiceMocks):
    def setUp(self):
        super().setUp()
        self.make_tpl()

    def post_job(self, copies=300):
        body = {"template": "test-tag", "items": [{"product": "apple-airpods-5-white", "copies": copies}]}
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post("/api/print-jobs/", body, format="json")
        return r

    def test_eager_job_done(self):
        self.m["compute_layout"].return_value = Layout(cols=7, rows=9, per_page=63, pages=5)
        r = self.post_job()
        self.assertEqual(r.status_code, 202)
        self.assertEqual(r.json()["status"], "queued")
        job = self.client.get(f"/api/print-jobs/{r.json()['id']}/").json()
        self.assertEqual((job["status"], job["pages"], job["tags"], job["template_version"]), ("done", 5, 300, 1))
        self.assertIsNotNone(job["duration_ms"])
        self.assertTrue(job["download_url"].endswith("/download/"))
        d = self.client.get(job["download_url"])
        self.assertEqual(d["Content-Type"], "application/pdf")
        self.assertEqual(b"".join(d.streaming_content), PDF)

    def test_job_uses_snapshot(self):
        r = self.post_job()
        self.client.patch("/api/templates/test-tag/", {"width_mm": 40}, format="json")
        job = PrintJob.objects.get(pk=r.json()["id"])
        self.assertEqual(job.request["_template"]["width_mm"], 25)

    def test_failed_job(self):
        self.m["html_to_pdf"].side_effect = RuntimeError("chromium упал")
        with self.assertLogs("core", "ERROR"):
            r = self.post_job()
        job = self.client.get(f"/api/print-jobs/{r.json()['id']}/").json()
        self.assertEqual((job["status"], job["error"], job["download_url"]), ("failed", "chromium упал", None))
        self.assertEqual(self.client.get(f"/api/print-jobs/{r.json()['id']}/download/").status_code, 409)

    def test_limit_and_404(self):
        self.assertEqual(self.post_job(copies=10001).status_code, 413)
        self.assertEqual(self.client.get(f"/api/print-jobs/{uuid.uuid4()}/").status_code, 404)

    def test_jobs_list_no_n_plus_one(self):
        for _ in range(3):
            self.post_job(copies=5)
        self.client.logout()  # без запросов сессии и пользователя
        with self.assertNumQueries(2):  # count + выборка с select_related
            r = self.client.get("/api/print-jobs/", {"status": "done"})
        self.assertEqual(r.json()["count"], 3)
        self.assertEqual(r.json()["results"][0]["template"], "test-tag")


class RealRenderTests(APITestCase):
    """Без моков: шаблоны из templates_library + настоящие сервисы core."""

    def setUp(self):
        call_command("seed", stdout=io.StringIO())

    def test_library_templates_valid_and_render(self):
        from core.services.validation import validate_template

        self.assertGreaterEqual(Template.objects.count(), 3)
        for t in Template.objects.all():
            self.assertEqual(validate_template(t.as_dict()), [], t.slug)
            r = self.client.get(f"/api/templates/{t.slug}/preview/", {"product": "apple-airpods-5-white"})
            self.assertContains(r, "<section", msg_prefix=t.slug)

    def test_text_weight_must_be_number(self):
        draft = {"width_mm": 40, "height_mm": 20, "elements": [
            {"id": "t", "type": "text", "x": 1, "y": 1, "w": 30, "h": 6, "bind": "name", "weight": "bold"}]}
        for url in ("/api/templates/preview/", "/api/templates/lint/"):
            r = self.client.post(url, {"template": draft}, format="json")
            self.assertEqual(r.status_code, 400, url)
            self.assertIn("weight", r.json()["errors"][0])

    def test_draft_preview_real_errors(self):
        draft = {"width_mm": 25, "height_mm": 28, "elements": [
            {"id": "qr", "type": "qr", "x": 4, "y": 9, "w": 17, "h": 17, "bind": "qr_data"},
            {"id": "title", "type": "text", "x": 1, "y": 1, "w": 40, "h": 6, "bind": "name"},
            {"type": "rect", "x": 0, "y": 0, "w": 5, "h": 5, "fill": "#f00"},
            {"id": "price", "type": "text", "x": 0, "y": 20, "w": 10, "h": 4, "bind": "nope"},
        ]}
        r = self.client.post("/api/templates/preview/", {"template": draft}, format="json")
        self.assertEqual(r.status_code, 400)
        errs = r.json()["errors"]
        self.assertTrue(errs[0].startswith("elements[1] (title): выходит за границы"), errs)
        self.assertTrue(errs[1].startswith("elements[3] (price): "), errs)
        draft["elements"] = draft["elements"][:1]
        r = self.client.post("/api/templates/preview/", {"template": draft}, format="json")
        self.assertContains(r, "<svg")

    def test_print_preview_moves_to_next_sheet(self):
        body = {"template": "full-installment", "items": [{"product": "apple-airpods-5-white", "copies": 9}]}
        html = self.client.post("/api/print/preview/", body, format="json").content.decode()
        self.assertGreater(html.count('class="sheet"'), 1)

    def test_print_real_pdf(self):
        from pypdf import PdfReader

        body = {"template": "mini-qr", "items": [{"product": "apple-airpods-5-white", "copies": 3},
                                                 {"product": "samsung-galaxy-s25-fe-128-white", "copies": 2}]}
        r = self.client.post("/api/print/", body, format="json")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.assertEqual(len(PdfReader(io.BytesIO(r.content)).pages), int(r["X-Pages"]))


class AuthTests(ServiceMocks):
    def setUp(self):
        super().setUp()
        self.make_tpl()
        self.client.logout()

    def test_anon_reads_previews_prints(self):
        self.assertEqual(self.client.get("/api/templates/").status_code, 200)
        self.assertEqual(self.client.get("/api/templates/test-tag/").status_code, 200)
        self.assertEqual(self.client.get("/api/templates/test-tag/preview/").status_code, 200)
        self.assertEqual(self.client.post("/api/templates/preview/", {"template": TPL}, format="json").status_code, 200)
        body = {"template": "test-tag", "items": [{"product": "apple-airpods-5-white"}]}
        self.assertEqual(self.client.post("/api/print/", body, format="json").status_code, 200)
        self.assertEqual(self.client.post("/api/print/preview/", body, format="json").status_code, 200)

    def test_anon_cannot_write(self):
        f = SimpleUploadedFile("t.json", json.dumps({**TPL, "slug": "x"}).encode())
        for r in [
            self.client.post("/api/templates/", {**TPL, "slug": "x"}, format="json"),
            self.client.put("/api/templates/test-tag/", TPL, format="json"),
            self.client.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json"),
            self.client.delete("/api/templates/test-tag/"),
            self.client.post("/api/templates/import/", {"file": f}),
        ]:
            self.assertEqual(r.status_code, 403)
            self.assertNotIn("WWW-Authenticate", r)  # без окна Basic в браузере
        self.assertEqual(Template.objects.get(slug="test-tag").version, 1)
        self.assertFalse(Template.objects.filter(slug="x").exists())

    def test_session_write_needs_csrf(self):
        c = APIClient(enforce_csrf_checks=True)
        c.force_login(self.user)
        self.assertEqual(c.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json").status_code, 403)
        c.get("/editor/")  # ставит csrftoken
        token = c.cookies["csrftoken"].value
        r = c.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json", HTTP_X_CSRFTOKEN=token)
        self.assertEqual((r.status_code, r.json()["version"]), (200, 2))
        # печать залогиненным тоже идёт с токеном (так шлют editor и mobile)
        body = {"template": "test-tag", "items": [{"product": "apple-airpods-5-white"}]}
        self.assertEqual(c.post("/api/print/", body, format="json", HTTP_X_CSRFTOKEN=token).status_code, 200)

    def test_basic_auth_for_curl(self):
        r = self.client.patch("/api/templates/test-tag/", {"width_mm": 30}, format="json",
                              HTTP_AUTHORIZATION="Basic " + base64.b64encode(b"editor:pw").decode())
        self.assertEqual(r.status_code, 200)


class LoginPageTests(APITestCase):
    def setUp(self):
        User.objects.create_user("demo", password="secret")

    def test_login_logout_flow(self):
        self.assertContains(self.client.get("/login/"), "Вход в")
        self.assertContains(self.client.get("/editor/"), 'id="btn-login"')
        self.assertContains(self.client.get("/editor/"), "window.ED_AUTH = false")
        r = self.client.post("/login/", {"username": "demo", "password": "nope"})
        self.assertContains(r, "Неверный логин или пароль")
        r = self.client.post("/login/", {"username": "demo", "password": "secret", "next": "/editor/"})
        self.assertRedirects(r, "/editor/", fetch_redirect_response=False)
        page = self.client.get("/editor/")
        self.assertContains(page, "window.ED_AUTH = true")
        self.assertContains(page, "Выйти")
        self.assertNotContains(page, 'id="btn-login"')
        self.assertRedirects(self.client.post("/logout/"), "/", fetch_redirect_response=False)
        self.assertContains(self.client.get("/editor/"), "window.ED_AUTH = false")


class DemoUserTests(APITestCase):
    def test_requires_env(self):
        with patch.dict("os.environ", {"DEMO_USER": "", "DEMO_PASSWORD": ""}):
            with self.assertRaises(CommandError):
                call_command("create_demo_user", stdout=io.StringIO())

    def test_creates_and_updates(self):
        with patch.dict("os.environ", {"DEMO_USER": "salon", "DEMO_PASSWORD": "one"}):
            call_command("create_demo_user", stdout=io.StringIO())
        with patch.dict("os.environ", {"DEMO_USER": "salon", "DEMO_PASSWORD": "two"}):
            call_command("create_demo_user", stdout=io.StringIO())
        u = User.objects.get(username="salon")
        self.assertTrue(u.check_password("two"))
        self.assertFalse(u.is_staff)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class StaleTests(ServiceMocks):
    AIRPODS = "apple-airpods-5-white"

    def setUp(self):
        super().setUp()
        self.make_tpl()

    def print_sync(self, pid=AIRPODS, copies=4):
        body = {"template": "test-tag", "items": [{"product": pid, "copies": copies}]}
        self.assertEqual(self.client.post("/api/print/", body, format="json").status_code, 200)

    def set_price(self, pid=AIRPODS, **kw):
        p = Product.objects.get(pk=pid)
        p.data = {**p.data, **kw}
        p.save()

    def test_sync_print_goes_to_history_without_file(self):
        self.print_sync()
        job = PrintJob.objects.get()
        self.assertEqual((job.status, job.tags, job.request["_items"][0][0]["id"]), ("done", 4, self.AIRPODS))
        r = self.client.get(f"/api/print-jobs/{job.id}/").json()
        self.assertIsNone(r["download_url"])
        self.assertEqual(self.client.get(f"/api/print-jobs/{job.id}/download/").status_code, 404)

    def test_stale_after_price_change(self):
        self.print_sync(copies=4)
        self.print_sync(copies=2)
        self.print_sync(pid="samsung-galaxy-s25-fe-128-white", copies=3)
        self.assertEqual(self.client.get("/api/products/stale/").json(), [])

        self.set_price(price_with_tariff=89990)
        r = self.client.get("/api/products/stale/").json()
        self.assertEqual(len(r), 1)
        s = r[0]
        # висит последний тираж (2), а не сумма всех печатей по этой цене (6)
        self.assertEqual((s["product"], s["copies"], s["printed_total"], s["changed"], s["template"]),
                         (self.AIRPODS, 2, 6, ["price_with_tariff"], "test-tag"))
        self.assertEqual((s["old"]["price_with_tariff"], s["new"]["price_with_tariff"]), (96012, 89990))
        self.assertIn("printed_at", s)

    def test_installment_change_and_only_latest_price_counts(self):
        self.print_sync(copies=3)                     # цена A
        self.set_price(price_with_tariff=90000)
        self.print_sync(copies=2)                     # перепечатали по B
        self.set_price(installment={"monthly_payment": 7000, "months": 12})
        s = self.client.get("/api/products/stale/").json()[0]
        self.assertEqual((s["copies"], s["printed_total"], s["changed"]), (2, 2, ["installment"]))
        self.assertEqual(s["old"]["price_with_tariff"], 90000)

    def test_lookup_shows_stale(self):
        qr = Product.objects.get(pk=self.AIRPODS).qr_data
        self.assertIsNone(self.client.get("/api/products/lookup/", {"qr": qr}).json()["stale"])
        self.print_sync()
        self.assertIsNone(self.client.get("/api/products/lookup/", {"qr": qr}).json()["stale"])
        self.set_price(price_without_tariff=89000)
        st = self.client.get("/api/products/lookup/", {"qr": qr}).json()["stale"]
        self.assertEqual((st["old"]["price_without_tariff"], st["new"]["price_without_tariff"]), (95990, 89000))

    def test_reprint_all_stale(self):
        self.print_sync(copies=4)
        self.print_sync(pid="samsung-galaxy-s25-fe-128-white", copies=3)
        self.set_price(price_with_tariff=89990)
        self.set_price(pid="samsung-galaxy-s25-fe-128-white", price_without_tariff=399990)

        self.client.logout()  # перепечатка доступна как обычная печать
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post("/api/products/stale/reprint/", {"template": "test-tag"}, format="json")
        self.assertEqual(r.status_code, 202)
        self.assertEqual((r.json()["products"], r.json()["tags"]), (2, 7))
        job = PrintJob.objects.get(pk=r.json()["id"])
        self.assertEqual(job.status, "done")
        items = {d["id"]: (d, c) for d, c in job.request["_items"]}
        self.assertEqual((items[self.AIRPODS][1], items[self.AIRPODS][0]["price_with_tariff"]), (4, 89990))
        sams = items["samsung-galaxy-s25-fe-128-white"]
        self.assertEqual((sams[1], sams[0]["price_without_tariff"]), (3, 399990))
        # после перепечатки по новым ценам устаревших нет
        self.assertEqual(self.client.get("/api/products/stale/").json(), [])
        r = self.client.post("/api/products/stale/reprint/", {"template": "test-tag"}, format="json")
        self.assertEqual(r.json(), {"errors": ["устаревших ценников нет"]})

    def test_landing_stats(self):
        self.print_sync(copies=4)
        self.set_price(price_with_tariff=1)
        r = self.client.get("/api/landing-stats/").json()
        self.assertEqual((r["a"], r["b"], r["stale"]), (4, 1, 1))
        self.assertEqual((r["c"], r["d"]), (Template.objects.count(), Product.objects.count()))

    def test_reprint_errors(self):
        self.print_sync()
        self.set_price(price_with_tariff=1)
        self.assertEqual(self.client.post("/api/products/stale/reprint/", {"template": "nope"}, format="json").status_code, 404)
        self.assertEqual(self.client.post("/api/products/stale/reprint/", {}, format="json").status_code, 400)
        with override_settings(PRINT_JOB_LIMIT=3):
            r = self.client.post("/api/products/stale/reprint/", {"template": "test-tag"}, format="json")
        self.assertEqual(r.status_code, 413)


class ProductSyncTests(ServiceMocks):
    AIRPODS = "apple-airpods-5-white"
    S25 = "samsung-galaxy-s25-fe-128-white"

    def post_csv(self, text, encoding="utf-8"):
        return self.client.post("/api/products/sync/", data=text.encode(encoding), content_type="text/csv")

    def test_requires_login(self):
        self.client.logout()
        r = self.client.post("/api/products/sync/", [{"id": self.AIRPODS, "price_with_tariff": 1}], format="json")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(Product.objects.get(pk=self.AIRPODS).data["price_with_tariff"], 96012)

    def test_json_upsert_partial(self):
        rows = [
            {"id": self.AIRPODS, "price_with_tariff": 89990},
            {"id": self.S25, "name": Product.objects.get(pk=self.S25).name},  # без изменений
            {"id": "xiaomi-15-256-black", "name": "Xiaomi 15 Black, 256 GB", "price_with_tariff": 399990,
             "qr_data": "https://activ.kz/shop/shorturl/xiaomi15/"},
        ]
        r = self.client.post("/api/products/sync/", rows, format="json").json()
        self.assertEqual((r["created"], r["updated"], r["unchanged"]), (1, 1, 1))
        ch = r["price_changed"]
        self.assertEqual([(c["product"], c["changed"]) for c in ch], [(self.AIRPODS, ["price_with_tariff"])])
        self.assertEqual((ch[0]["old"]["price_with_tariff"], ch[0]["new"]["price_with_tariff"]), (96012, 89990))
        p = Product.objects.get(pk=self.AIRPODS)
        # остальные поля товара не потерялись
        self.assertEqual((p.data["price_without_tariff"], p.data["tariff"]["internet_gb"], p.qr_data[:8]),
                         (95990, 10, "https://"))
        new = Product.objects.get(pk="xiaomi-15-256-black")
        self.assertEqual((new.currency, new.qr_data), ("KZT", "https://activ.kz/shop/shorturl/xiaomi15/"))
        self.assertEqual(self.client.get("/api/products/lookup/", {"qr": new.qr_data}).json()["id"], new.pk)

    def test_sample_csv_from_1c(self):
        with open(settings.BASE_DIR / "samples" / "prices_update.csv", "rb") as f:
            r = self.client.post("/api/products/sync/", {"file": SimpleUploadedFile("prices.csv", f.read())}).json()
        self.assertEqual((r["created"], r["updated"], r["unchanged"]), (0, 2, 2))
        ch = {c["product"]: c for c in r["price_changed"]}
        self.assertEqual(set(ch), {self.AIRPODS, self.S25})
        self.assertEqual(ch[self.S25]["new"]["price_with_tariff"], 379992)  # "379 992" из 1С
        self.assertEqual(ch[self.S25]["new"]["installment"], {"monthly_payment": 63332, "months": 6})
        self.assertIn("installment", ch[self.S25]["changed"])

    def test_csv_cp1251_and_comma(self):
        text = "id;name;price_with_tariff\nnokia-3310-blue;Нокиа 3310 Синий;19 990\n"
        r = self.post_csv(text, "cp1251").json()
        self.assertEqual(r["created"], 1)
        p = Product.objects.get(pk="nokia-3310-blue")
        self.assertEqual((p.name, p.data["price_with_tariff"]), ("Нокиа 3310 Синий", 19990))
        r = self.post_csv('id,price_with_tariff,installment.months\nnokia-3310-blue,"18990",6\n').json()
        self.assertEqual(r["updated"], 1)
        p.refresh_from_db()
        self.assertEqual((p.data["price_with_tariff"], p.data["installment"]), (18990, {"months": 6}))

    def test_errors_write_nothing(self):
        rows = [{"id": self.AIRPODS, "price_with_tariff": 1},
                {"id": "", "name": "x"},
                {"id": "new-one"},
                {"id": self.S25, "price_without_tariff": "дорого"},
                {"id": self.AIRPODS, "price_with_tariff": 2}]
        r = self.client.post("/api/products/sync/", rows, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["errors"], [
            "rows[1]: id обязателен, только латиница, цифры, - и _",
            "rows[2] (new-one): новому товару нужен name",
            "rows[3] (samsung-galaxy-s25-fe-128-white): price_without_tariff не число: 'дорого'",
            "rows[4] (apple-airpods-5-white): id повторяется",
        ])
        self.assertEqual(Product.objects.get(pk=self.AIRPODS).data["price_with_tariff"], 96012)
        self.assertEqual(self.client.post("/api/products/sync/", {"a": 1}, format="json").status_code, 400)
        with override_settings(SYNC_LIMIT=1):
            r = self.client.post("/api/products/sync/", rows[:2], format="json")
        self.assertEqual(r.status_code, 413)

    def test_sync_rejects_negative_and_nan_prices(self):
        before = Product.objects.get(pk=self.AIRPODS).data["price_with_tariff"]
        for v in ("-1", "nan", "inf"):
            r = self.post_csv(f"id;price_with_tariff\n{self.AIRPODS};{v}\n")
            self.assertEqual(r.status_code, 400, v)
        self.assertEqual(Product.objects.get(pk=self.AIRPODS).data["price_with_tariff"], before)

    def test_sync_makes_printed_tags_stale(self):
        body = {"template": "test-tag", "items": [{"product": self.AIRPODS, "copies": 5}]}
        self.make_tpl()
        self.client.post("/api/print/", body, format="json")
        with open(settings.BASE_DIR / "samples" / "prices_update.csv", encoding="utf-8") as f:
            r = self.post_csv(f.read()).json()
        ch = {c["product"]: c for c in r["price_changed"]}
        self.assertEqual((ch[self.AIRPODS]["printed_copies"], ch[self.S25]["printed_copies"]), (5, 0))
        stale = self.client.get("/api/products/stale/").json()
        self.assertEqual([(s["product"], s["copies"]) for s in stale], [(self.AIRPODS, 5)])
