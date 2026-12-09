from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from core.models import PrintJob, Template
from ops import stats
from ops.diff import diff_templates
from ops.models import TemplateVersion

TPL = {
    "slug": "mini", "name": "Мини", "width_mm": 25, "height_mm": 28,
    "elements": [
        {"id": "title", "type": "text", "x": 1, "y": 1, "w": 23, "h": 6, "bind": "name", "font_size": 6},
        {"id": "qr", "type": "qr", "x": 4, "y": 9, "w": 17, "h": 17, "bind": "qr_data"},
    ],
}


def edit(t, **changes):
    data = {**t.data, **changes}
    t.data, t.version = data, t.version + 1
    t.save()
    return t


class DiffTests(APITestCase):
    def test_elements_by_id(self):
        new = {**TPL, "width_mm": 30, "elements": [
            {**TPL["elements"][0], "font_size": 8},
            {"id": "price", "type": "text", "x": 1, "y": 20, "w": 20, "h": 5, "bind": "price"},
        ]}
        d = diff_templates(TPL, new)
        self.assertEqual(d["props"], {"width_mm": [25, 30]})
        self.assertEqual([e["id"] for e in d["added"]], ["price"])
        self.assertEqual([e["id"] for e in d["removed"]], ["qr"])
        self.assertEqual(d["changed"], [{"id": "title", "fields": {"font_size": [6, 8]}}])

    def test_same(self):
        self.assertEqual(diff_templates(TPL, TPL), {"props": {}, "added": [], "removed": [], "changed": []})


class VersionTests(APITestCase):
    def setUp(self):
        self.t = Template.objects.create(slug="mini", name="Мини", data=TPL)

    def test_snapshot_on_create_and_version_bump(self):
        self.assertEqual(list(self.t.versions.values_list("n", flat=True)), [1])
        self.t.save()  # version не выросла: снапшота нет
        self.assertEqual(self.t.versions.count(), 1)
        edit(self.t, width_mm=30)
        self.assertEqual(list(self.t.versions.values_list("n", flat=True)), [2, 1])
        self.assertEqual(self.t.versions.get(n=2).data["width_mm"], 30)
        self.assertEqual(self.t.versions.get(n=2).data["version"], 2)

    def test_snapshot_via_api_put(self):
        u = User.objects.create_user("demo", password="x")
        self.client.force_authenticate(u)
        r = self.client.put("/api/templates/mini/", {**TPL, "width_mm": 40}, format="json")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual(self.t.versions.count(), 2)

    def test_list(self):
        edit(self.t, width_mm=30)
        r = self.client.get("/api/templates/mini/versions/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual([v["n"] for v in r.json()], [2, 1])
        self.assertEqual(r.json()[0]["elements"], 2)

    def test_list_404(self):
        self.assertEqual(self.client.get("/api/templates/nope/versions/").status_code, 404)

    def test_diff_default_to_current(self):
        edit(self.t, width_mm=30)
        edit(self.t, background="#000")
        r = self.client.get("/api/templates/mini/versions/1/diff/")
        self.assertEqual(r.status_code, 200)
        body = r.json()
        self.assertEqual((body["from"], body["to"]), (1, 3))
        self.assertEqual(body["props"], {"background": [None, "#000"], "width_mm": [25, 30]})

    def test_diff_to(self):
        edit(self.t, width_mm=30)
        edit(self.t, background="#000")
        body = self.client.get("/api/templates/mini/versions/2/diff/?to=1").json()
        self.assertEqual(body["props"], {"width_mm": [30, 25]})

    def test_diff_404_and_400(self):
        self.assertEqual(self.client.get("/api/templates/mini/versions/9/diff/").status_code, 404)
        self.assertEqual(self.client.get("/api/templates/mini/versions/1/diff/?to=7").status_code, 404)
        self.assertEqual(self.client.get("/api/templates/mini/versions/1/diff/?to=x").status_code, 400)

    def test_restore_needs_login(self):
        r = self.client.post("/api/templates/mini/versions/1/restore/")
        self.assertIn(r.status_code, (401, 403))

    def test_restore(self):
        edit(self.t, width_mm=30)
        self.client.force_authenticate(User.objects.create_user("demo", password="x"))
        r = self.client.post("/api/templates/mini/versions/1/restore/")
        self.assertEqual(r.status_code, 200, r.content)
        self.assertEqual((r.json()["version"], r.json()["width_mm"]), (3, 25))
        self.t.refresh_from_db()
        self.assertEqual(self.t.version, 3)
        self.assertEqual(self.t.versions.get(n=3).data["width_mm"], 25)
        # восстановление текущего содержимого версию не двигает
        r = self.client.post("/api/templates/mini/versions/3/restore/")
        self.assertEqual(r.json()["version"], 3)
        self.assertEqual(TemplateVersion.objects.count(), 3)


def job(t, tags, ms, status="done", **kw):
    return PrintJob.objects.create(template=t, template_version=t.version, request={}, status=status,
                                   tags=tags, duration_ms=ms, **kw)


class StatsTests(APITestCase):
    def setUp(self):
        self.t = Template.objects.create(slug="mini", name="Мини", data=TPL)

    def test_percentile(self):
        self.assertIsNone(stats.percentile([], 0.5))
        vals = list(range(1, 101))
        self.assertEqual(stats.percentile(vals, 0.5), 50)
        self.assertEqual(stats.percentile(vals, 0.95), 95)
        self.assertEqual(stats.percentile([7], 0.95), 7)

    def test_numbers(self):
        job(self.t, 4, 1000)
        job(self.t, 8, 3000)
        job(self.t, 100, None, status="queued")
        job(self.t, 5, 500, status="failed")
        self.assertEqual(stats.tags_printed(), 12)
        self.assertEqual(stats.jobs_by_status(), {"queued": 1, "running": 0, "done": 2, "failed": 1})
        r = stats.render_seconds()
        self.assertEqual((r["sum"], r["count"]), (4.0, 2))
        self.assertEqual(r["quantiles"], {0.5: 1.0, 0.95: 3.0})
        self.assertEqual(stats.top_templates()[0]["tags"], 12)
        hours = stats.tags_by_hour()
        self.assertEqual(len(hours), 24)
        self.assertEqual(hours[-1][1], 12)
        self.assertEqual(sum(n for _, n in hours), 12)

    def test_old_jobs_outside_window(self):
        j = job(self.t, 3, 100)
        PrintJob.objects.filter(pk=j.pk).update(created_at=timezone.now() - timedelta(days=2))
        self.assertEqual(sum(n for _, n in stats.tags_by_hour()), 0)
        self.assertEqual(stats.tags_printed(since=timezone.now() - timedelta(days=1)), 0)
        self.assertEqual(stats.tags_printed(), 3)


class MetricsTests(APITestCase):
    def test_empty(self):
        r = self.client.get("/metrics")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r["Content-Type"].startswith("text/plain; version=0.0.4"))
        body = r.content.decode()
        self.assertIn("pricetags_tags_printed_total 0\n", body)
        self.assertIn('pricetags_render_seconds{quantile="0.95"} NaN', body)
        self.assertNotIn("pricetags_queue_depth", body)  # без Redis метрики нет

    def test_values(self):
        t = Template.objects.create(slug="mini", name="Мини", data=TPL)
        job(t, 4, 1200)
        job(t, 6, 800)
        job(t, 1, None, status="queued")
        body = self.client.get("/metrics").content.decode()
        self.assertIn("# TYPE pricetags_tags_printed_total counter", body)
        self.assertIn("pricetags_tags_printed_total 10\n", body)
        self.assertIn('pricetags_jobs_total{status="done"} 2\n', body)
        self.assertIn('pricetags_jobs_total{status="queued"} 1\n', body)
        self.assertIn('pricetags_jobs_total{status="failed"} 0\n', body)
        self.assertIn('pricetags_render_seconds{quantile="0.5"} 0.8\n', body)
        self.assertIn("pricetags_render_seconds_sum 2.0\n", body)
        self.assertIn("pricetags_render_seconds_count 2\n", body)
        for line in body.splitlines():  # каждая строка: комментарий или "имя{метки} число"
            self.assertRegex(line, r'^(# (HELP|TYPE) \w+ .+|\w+(\{[^}]*\})? (NaN|-?[\d.]+))$')

    @override_settings(REDIS_URL="redis://localhost:1/0")
    def test_queue_depth(self):
        with patch("redis.Redis.from_url") as m:
            m.return_value.llen.return_value = 3
            body = self.client.get("/metrics").content.decode()
        self.assertIn("pricetags_queue_depth 3\n", body)

    def test_stale(self):
        with patch.object(stats, "stale", return_value={"products": 2, "tags": 9}):
            body = self.client.get("/metrics").content.decode()
        self.assertIn("pricetags_stale_products 2\n", body)
        self.assertIn("pricetags_stale_tags 9\n", body)


class StatsPageTests(APITestCase):
    def test_empty(self):
        r = self.client.get("/stats/")
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "Пока ничего не печатали")
        self.assertContains(r, "<svg")

    def test_no_pricing_yet(self):
        with patch("importlib.util.find_spec", return_value=None):
            self.assertIsNone(stats.stale())
            r = self.client.get("/stats/")
        self.assertContains(r, "появится вместе с /api/products/stale/")

    def test_with_jobs(self):
        t = Template.objects.create(slug="mini", name="Мини QR", data=TPL)
        job(t, 4, 1200)
        job(t, 6, 800)
        job(t, 2, None, status="failed")
        r = self.client.get("/stats/")
        self.assertEqual((r.context["today"], r.context["total"]), (10, 10))
        self.assertEqual((r.context["p50"], r.context["p95"]), (800, 1200))
        self.assertEqual(r.context["chart"]["max"], 10)
        self.assertContains(r, "Мини QR")
        self.assertContains(r, 'class="pill failed">failed<b>1</b>', html=False)
        # ru-локаль не должна превращать координаты SVG в "12,5"
        svg = r.content.decode().split("<svg", 1)[1].split("</svg>", 1)[0]
        self.assertNotRegex(svg, r'(x|y|width|height)="\d+,\d')

    def test_stale_card(self):
        with patch.object(stats, "stale", return_value={"products": 2, "tags": 9}):
            r = self.client.get("/stats/")
        self.assertContains(r, "2 товара с новой ценой")

    def test_chart(self):
        from datetime import datetime

        from ops.views import chart
        hours = [(datetime(2026, 1, 1, h), n) for h, n in enumerate([0, 5, 10])]
        c = chart(hours, w=324, h=224, pad=24)
        self.assertEqual([b["h"] for b in c["bars"]], [0, 100, 200])
        self.assertEqual(c["bars"][2]["y"], 0)
        self.assertEqual(chart([(datetime(2026, 1, 1), 0)])["max"], 0)


class PluralTests(APITestCase):
    def test_ru(self):
        from ops.views import plural
        got = [plural(n, "товар", "товара", "товаров") for n in (0, 1, 2, 5, 11, 12, 21, 22, 25, 111)]
        self.assertEqual(got, ["товаров", "товар", "товара", "товаров", "товаров", "товаров", "товар", "товара",
                               "товаров", "товаров"])
