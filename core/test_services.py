from django.test import SimpleTestCase

from core.services.formatting import NNBSP, money, render_template_string, resolve
from core.services.layout import compute_layout
from core.services.units import to_mm

PRODUCT = {
    "id": "samsung-galaxy-s25-fe-128-white",
    "name": "Samsung Galaxy S25 FE 5G White, 128 GB",
    "currency": "KZT",
    "price_without_tariff": 414990,
    "price_with_tariff": 414996,
    "installment": {"monthly_payment": 69166, "months": 6},
    "tariff": {"minutes_to_other_networks": 120, "internet_gb": 30},
    "qr_data": "https://activ.kz/shop/shorturl/yvFZiX/",
}


class UnitsTest(SimpleTestCase):
    def test_to_mm(self):
        self.assertEqual(to_mm(85), 85.0)
        self.assertEqual(to_mm("85mm"), 85.0)
        self.assertEqual(to_mm("8.5cm"), 85.0)
        self.assertEqual(to_mm(" 12,5 "), 12.5)
        with self.assertRaises(ValueError):
            to_mm("abc")


class FormattingTest(SimpleTestCase):
    def test_money(self):
        self.assertEqual(money(414996), f"414{NNBSP}996")
        self.assertEqual(money(999), "999")
        self.assertEqual(money(1234567.6), f"1{NNBSP}234{NNBSP}568")

    def test_resolve(self):
        self.assertEqual(resolve(PRODUCT, "installment.months"), 6)
        self.assertEqual(resolve(PRODUCT, "name"), PRODUCT["name"])
        with self.assertRaises(KeyError):
            resolve(PRODUCT, "installment.nope")
        with self.assertRaises(KeyError):
            resolve(PRODUCT, "name.x")

    def test_template_string(self):
        s = render_template_string("{installment.monthly_payment|money} x {installment.months}", PRODUCT)
        self.assertEqual(s, f"69{NNBSP}166 x 6")
        s = render_template_string("{price_with_tariff|money} {currency|symbol}", PRODUCT)
        self.assertEqual(s, f"414{NNBSP}996 ₸")
        self.assertEqual(render_template_string("{currency|symbol|upper}!", PRODUCT), "₸!")
        self.assertEqual(render_template_string("без плейсхолдеров", PRODUCT), "без плейсхолдеров")

    def test_unknown_filter(self):
        with self.assertRaises(ValueError):
            render_template_string("{name|bold}", PRODUCT)


class LayoutTest(SimpleTestCase):
    def test_full_installment_per_page(self):
        lay = compute_layout(85, 67, 8)
        self.assertEqual((lay.cols, lay.rows, lay.per_page, lay.pages), (2, 4, 8, 1))

    def test_other_sizes(self):
        self.assertEqual(compute_layout(25, 28, 1).per_page, 63)
        self.assertEqual(compute_layout(60, 85, 1).per_page, 9)

    def test_wraps_to_next_pages(self):
        lay = compute_layout(85, 67, 30)
        self.assertEqual(lay.pages, 4)
        self.assertEqual(len(lay.positions), 30)
        self.assertEqual(lay.positions[7][0], 0)
        self.assertEqual(lay.positions[8], (1,) + lay.positions[0][1:])
        self.assertEqual(lay.positions[29][0], 3)

    def test_grid_inside_page(self):
        lay = compute_layout(85, 67, 8)
        for _, x, y in lay.positions:
            self.assertGreaterEqual(x, 8)
            self.assertGreaterEqual(y, 8)
            self.assertLessEqual(x + 85, 202)
            self.assertLessEqual(y + 67, 289)
        # соседние по горизонтали через зазор
        self.assertAlmostEqual(lay.positions[1][1] - lay.positions[0][1], 87)

    def test_zero_count(self):
        self.assertEqual(compute_layout(85, 67, 0).pages, 0)

    def test_too_big(self):
        with self.assertRaises(ValueError):
            compute_layout(220, 10, 1)
        with self.assertRaises(ValueError):
            compute_layout(50, 290, 1)
