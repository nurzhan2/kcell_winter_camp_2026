import copy

from django.urls import reverse
from rest_framework.test import APITestCase

from core.models import Product, Template
from core.test_services import CLEAN, PRODUCT


def small_qr():
    t = copy.deepcopy(CLEAN)
    t["elements"][3].update(w=12, h=12)
    return t


class LintApiTest(APITestCase):
    def setUp(self):
        Product.from_dict(PRODUCT)

    def test_lint_clean(self):
        r = self.client.post(reverse("template-lint"), {"template": CLEAN}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"score": 100, "grade": "A", "issues": []})

    def test_lint_finds_issue(self):
        r = self.client.post(reverse("template-lint"), {"template": small_qr(), "product": PRODUCT["id"]}, format="json")
        issue = r.json()["issues"][0]
        self.assertEqual((issue["code"], issue["element_id"], issue["level"]), ("qr_too_small", "qr", "error"))
        self.assertEqual(r.json()["score"], 85)

    def test_lint_draft_without_slug(self):
        t = {k: v for k, v in CLEAN.items() if k not in ("slug", "name")}
        r = self.client.post(reverse("template-lint"), {"template": t}, format="json")
        self.assertEqual(r.status_code, 200)

    def test_lint_invalid_template_400(self):
        t = copy.deepcopy(CLEAN)
        t["elements"][0]["type"] = "star"
        r = self.client.post(reverse("template-lint"), {"template": t}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertTrue(r.json()["errors"][0].startswith("elements[0] (title)"))

    def test_lint_unknown_product_404(self):
        r = self.client.post(reverse("template-lint"), {"template": CLEAN, "product": "nope"}, format="json")
        self.assertEqual(r.status_code, 404)

    def test_lint_route_wins_over_template_slug(self):
        self.assertEqual(self.client.post("/api/templates/lint/", {"template": CLEAN}, format="json").status_code, 200)
        self.assertEqual(Template.objects.count(), 0)

    def test_autofix(self):
        r = self.client.post(reverse("template-autofix"), {"template": small_qr()}, format="json")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual(body["before"]["score"], 85)
        self.assertEqual(body["lint"]["score"], 100)
        qr = body["template"]["elements"][3]
        self.assertEqual((qr["w"], qr["h"]), (15, 15))

    def test_autofix_requires_template(self):
        r = self.client.post(reverse("template-autofix"), {}, format="json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("errors", r.json())

    def test_schema_has_routes(self):
        r = self.client.get("/api/schema/")
        self.assertContains(r, "/api/templates/lint/")
        self.assertContains(r, "/api/templates/autofix/")


from unittest import mock  # noqa: E402

from django.core.files.uploadedfile import SimpleUploadedFile  # noqa: E402

from core.services import ai  # noqa: E402
from core.test_services import FakeClient, reply  # noqa: E402

GEN = "/api/templates/generate/"


class AiApiTest(APITestCase):
    def test_status_disabled(self):
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": ""}):
            self.assertEqual(self.client.get("/api/ai/status").json()["enabled"], False)
            r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertIn("ANTHROPIC_API_KEY", r.json()["errors"][0])

    @mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_status_enabled(self):
        body = self.client.get("/api/ai/status/").json()
        self.assertEqual((body["enabled"], body["model"]), (True, ai.MODEL))

    @mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_generate_json(self):
        fake = FakeClient(reply(small_qr()), reply(CLEAN))
        with mock.patch.object(ai, "_client", return_value=fake):
            r = self.client.post(GEN, {"prompt": "мини-ценник"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["iterations"], 2)
        self.assertEqual(r.json()["lint"]["grade"], "A")
        self.assertEqual(Template.objects.count(), 0)

    @mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_generate_multipart_image(self):
        fake = FakeClient(reply(CLEAN))
        img = SimpleUploadedFile("tag.png", b"\x89PNG\r\n\x1a\nxxxx", content_type="image/png")
        with mock.patch.object(ai, "_client", return_value=fake):
            r = self.client.post(GEN, {"image": img}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(fake.calls[0]["messages"][0]["content"][0]["type"], "image")

    @mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_generate_bad_input(self):
        self.assertEqual(self.client.post(GEN, {}, format="json").status_code, 400)
        img = SimpleUploadedFile("x.txt", b"hello", content_type="text/plain")
        with mock.patch.object(ai, "_client", return_value=FakeClient()):
            r = self.client.post(GEN, {"image": img}, format="multipart")
        self.assertEqual(r.status_code, 400)

    @mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "test"})
    def test_generate_gives_up_422(self):
        with mock.patch.object(ai, "_client", return_value=FakeClient(*[reply("нет")] * 3)):
            r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
        self.assertEqual(r.status_code, 422)
