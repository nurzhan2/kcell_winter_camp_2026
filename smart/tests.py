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
from django.contrib.auth.models import User  # noqa: E402
from django.core.cache import cache  # noqa: E402

from smart.views import AIRateThrottle  # noqa: E402

GEN = "/api/templates/generate/"


class AiApiTest(APITestCase):
    def setUp(self):
        cache.clear()  # счётчики лимита живут в кэше и не должны переходить между тестами
        self.user = User.objects.create_user("editor", password="pw")
        self.client.force_login(self.user)

    def test_status_disabled(self):
        with mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": ""}):
            self.assertEqual(self.client.get("/api/ai/status").json()["enabled"], False)
            r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
        self.assertEqual(r.status_code, 503)
        self.assertIn("PRICETAGS_AI_KEY", r.json()["errors"][0])

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_status_enabled(self):
        body = self.client.get("/api/ai/status/").json()
        self.assertEqual((body["enabled"], body["model"]), (True, ai.MODEL))

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_generate_json(self):
        fake = FakeClient(reply(small_qr()), reply(CLEAN))
        with mock.patch.object(ai, "_client", return_value=fake):
            r = self.client.post(GEN, {"prompt": "мини-ценник"}, format="json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["iterations"], 2)
        self.assertEqual(r.json()["lint"]["grade"], "A")
        self.assertEqual(Template.objects.count(), 0)

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_generate_multipart_image(self):
        fake = FakeClient(reply(CLEAN))
        img = SimpleUploadedFile("tag.png", b"\x89PNG\r\n\x1a\nxxxx", content_type="image/png")
        with mock.patch.object(ai, "_client", return_value=fake):
            r = self.client.post(GEN, {"image": img}, format="multipart")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(fake.calls[0]["messages"][0]["content"][0]["type"], "image")

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_generate_bad_input(self):
        self.assertEqual(self.client.post(GEN, {}, format="json").status_code, 400)
        img = SimpleUploadedFile("x.txt", b"hello", content_type="text/plain")
        with mock.patch.object(ai, "_client", return_value=FakeClient()):
            r = self.client.post(GEN, {"image": img}, format="multipart")
        self.assertEqual(r.status_code, 400)

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_generate_gives_up_422(self):
        with mock.patch.object(ai, "_client", return_value=FakeClient(*[reply("нет")] * 3)):
            r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
        self.assertEqual(r.status_code, 422)


class AiAccessTest(APITestCase):
    RESULT = {"template": CLEAN, "lint": {"score": 100, "grade": "A", "issues": []},
              "iterations": 1, "log": [], "steps": []}

    def setUp(self):
        cache.clear()

    def test_guest_403_and_model_not_called(self):
        for key in ("test", ""):  # и при включённом, и при выключенном ИИ
            with mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": key}),                     mock.patch.object(ai, "generate_template") as gen:
                r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
            self.assertEqual(r.status_code, 403)
            self.assertNotIn("WWW-Authenticate", r)
            gen.assert_not_called()
        # статус для кнопки остаётся открытым
        self.assertEqual(self.client.get("/api/ai/status/").status_code, 200)

    def test_default_rate(self):
        self.assertEqual(AIRateThrottle().get_rate(), "20/hour")

    @mock.patch.dict("os.environ", {"PRICETAGS_AI_KEY": "test"})
    def test_limit_20_per_hour_per_user(self):
        a = User.objects.create_user("a", password="pw")
        b = User.objects.create_user("b", password="pw")
        self.client.force_login(a)
        with mock.patch.object(ai, "generate_template", return_value=self.RESULT) as gen:
            for _ in range(20):
                self.assertEqual(self.client.post(GEN, {"prompt": "ценник"}, format="json").status_code, 200)
            r = self.client.post(GEN, {"prompt": "ценник"}, format="json")
            self.assertEqual(r.status_code, 429)
            self.assertTrue(r.json()["errors"][0].startswith("слишком много запросов, повторите через"))
            self.assertGreater(int(r["Retry-After"]), 0)
            self.assertEqual(gen.call_count, 20)  # 21-й до модели не дошёл
            # лимит личный: другой пользователь не заблокирован
            self.client.force_login(b)
            self.assertEqual(self.client.post(GEN, {"prompt": "ценник"}, format="json").status_code, 200)
