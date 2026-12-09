from rest_framework.test import APITestCase


class PageTests(APITestCase):
    def test_pages(self):
        for url in ["/", "/editor/", "/m/", "/api/docs/"]:
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.assertEqual(self.client.get("/dashboard/").status_code, 404)
