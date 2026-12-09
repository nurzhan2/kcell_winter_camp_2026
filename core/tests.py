import io

from rest_framework.test import APITestCase


class PageTests(APITestCase):
    def test_pages(self):
        for url in ["/", "/editor/", "/m/", "/api/docs/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/dashboard/").status_code, 404)


class SeedTests(APITestCase):
    def test_seed_idempotent(self):
        from django.core.management import call_command

        from core.models import Product

        call_command("seed", stdout=io.StringIO())
        call_command("seed", stdout=io.StringIO())
        p = Product.objects.get(id="apple-airpods-5-white")
        self.assertEqual(p.data["installment"]["months"], 12)
        self.assertTrue(p.qr_data.startswith("https://"))
