from rest_framework.test import APITestCase


class ApiTests(APITestCase):
    def make_sub(self, phone="+77011234567"):
        r = self.client.post("/api/subscribers/", {"phone": phone, "name": "Test"})
        self.assertEqual(r.status_code, 201)
        return r.json()

    def test_subscriber_flow(self):
        sub = self.make_sub()
        self.assertEqual(self.client.post("/api/subscribers/", {"phone": sub["phone"], "name": "X"}).status_code, 400)
        r = self.client.post(f"/api/subscribers/{sub['id']}/topup/", {"amount": "500"})
        self.assertEqual(r.json()["balance"], "500.00")
        self.assertEqual(self.client.post(f"/api/subscribers/{sub['id']}/topup/", {"amount": "-1"}).status_code, 400)
        self.assertEqual(self.client.get("/api/subscribers/999/").status_code, 404)

    def test_tickets(self):
        sub = self.make_sub()
        t = self.client.post("/api/tickets/", {"subscriber": sub["id"], "title": "no internet"}).json()
        self.client.patch(f"/api/tickets/{t['id']}/", {"status": "closed"})
        r = self.client.get("/api/tickets/", {"status": "closed"}).json()
        self.assertEqual(r["results"][0]["id"], t["id"])
        self.assertEqual(self.client.get("/api/tickets/stats/").json(), {"closed": 1})

    def test_html_page(self):
        self.assertContains(self.client.get("/dashboard/"), "Тикеты")
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/api/docs/").status_code, 200)
