import asyncio
import io
import threading

from django.test import SimpleTestCase
from pypdf import PdfReader

from core.services.formatting import NNBSP, money, render_template_string, resolve
from core.services.layout import compute_layout
from unittest import mock

from core.services import pdf as pdfmod
from core.services.pdf import html_to_pdf, split_document
from core.services.render import TagCache, fit_font, render_document_html, render_tag_html, tag_cache
from core.services.units import to_mm
from core.services.validation import validate_template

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

# пример full-installment из agents/CONTRACT.md
TEMPLATE = {
    "slug": "full-installment",
    "name": "Полный: рассрочка + тариф + QR",
    "version": 1,
    "width_mm": 85, "height_mm": 67,
    "background": "#ffffff",
    "border": {"color": "#b5b5b5", "style": "dashed", "radius_mm": 3},
    "elements": [
        {"id": "title", "type": "text", "x": 2, "y": 1.5, "w": 81, "h": 4,
         "bind": "name", "font_size": 7, "weight": 400, "align": "center", "color": "#111", "fit": "shrink"},
        {"id": "plate", "type": "rect", "x": 20, "y": 6, "w": 45, "h": 9, "fill": "#8b2fc9", "radius_mm": 1.5},
        {"id": "installment", "type": "text", "x": 20, "y": 6, "w": 45, "h": 9,
         "template": "{installment.monthly_payment|money} x {installment.months}",
         "font_size": 16, "weight": 700, "color": "#fff", "align": "center", "valign": "middle"},
        {"id": "months", "type": "text", "x": 20, "y": 15.5, "w": 45, "h": 4,
         "template": "ай / мес", "font_size": 7, "align": "center"},
        {"id": "price", "type": "text", "x": 5, "y": 48, "w": 25, "h": 5,
         "template": "{price_with_tariff|money} {currency|symbol}", "font_size": 10, "weight": 700},
        {"id": "qr", "type": "qr", "x": 62, "y": 24, "w": 17, "h": 17, "bind": "qr_data", "color": "#000"},
        {"id": "dot", "type": "circle", "x": 0, "y": 0, "w": 4, "h": 4, "fill": "#f26f21"},
        {"id": "sep", "type": "line", "x": 5, "y": 46, "w": 75, "h": 0, "color": "#ccc"},
        {"id": "kz", "type": "text", "x": 5, "y": 55, "w": 75, "h": 5,
         "template": "Барлық бөліп төлеу нұсқалары", "font_size": 6},
    ],
}


def tpl(**changes):
    import copy
    t = copy.deepcopy(TEMPLATE)
    t.update(changes)
    return t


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


class ValidationTest(SimpleTestCase):
    def errs(self, t, **kw):
        return validate_template(t, **kw)

    def test_valid(self):
        self.assertEqual(self.errs(TEMPLATE), [])
        self.assertEqual(self.errs(TEMPLATE, product=PRODUCT), [])

    def test_sizes_in_cm(self):
        self.assertEqual(self.errs(tpl(width_mm="8.5cm", height_mm="67mm")), [])

    def test_required(self):
        e = self.errs({"elements": []})
        self.assertTrue(any("slug" in x for x in e))
        self.assertTrue(any("width_mm" in x for x in e))
        self.assertEqual(self.errs([]), ["шаблон должен быть JSON-объектом"])

    def test_out_of_bounds(self):
        t = tpl()
        t["elements"][0]["w"] = 90
        e = self.errs(t)
        self.assertEqual(len(e), 1)
        self.assertIn("title", e[0])
        self.assertIn("границы", e[0])

    def test_unknown_type(self):
        t = tpl(elements=[{"id": "a", "type": "video", "x": 0, "y": 0, "w": 1, "h": 1}])
        self.assertIn("type", self.errs(t)[0])

    def test_bad_bind(self):
        t = tpl()
        t["elements"][0]["bind"] = "brand.name"
        self.assertIn("brand.name", self.errs(t)[0])

    def test_bad_placeholder_and_filter(self):
        t = tpl()
        t["elements"][4]["template"] = "{price|money} {currency|bold}"
        e = self.errs(t)
        self.assertEqual(len(e), 2)
        self.assertIn("price", e[0])
        self.assertIn("bold", e[1])

    def test_text_needs_source(self):
        t = tpl(elements=[{"id": "a", "type": "text", "x": 0, "y": 0, "w": 1, "h": 1}])
        self.assertIn("bind или template", self.errs(t)[0])

    def test_duplicate_id(self):
        t = tpl()
        t["elements"][1]["id"] = "title"
        self.assertTrue(any("повторяется" in x for x in self.errs(t)))

    def test_stroke_decoration_static(self):
        t = tpl()
        t["elements"][1].update(stroke="#8b2fc9", stroke_width=0.5)
        t["elements"][4]["decoration"] = "line-through"
        t["elements"].append({"id": "static", "type": "text", "x": 0, "y": 60, "w": 20, "h": 4,
                              "template": "Trade-In"})
        self.assertEqual(self.errs(t), [])

    def test_bad_stroke_and_decoration(self):
        t = tpl()
        t["elements"][1].update(stroke="red;x:y", stroke_width=0)
        t["elements"][4]["decoration"] = "blink"
        t["elements"][3]["template"] = 42
        e = self.errs(t)
        self.assertEqual(len(e), 4)
        self.assertTrue(any("stroke должен" in x for x in e))
        self.assertTrue(any("stroke_width" in x for x in e))
        self.assertTrue(any("decoration" in x for x in e))
        self.assertTrue(any("template должен" in x for x in e))

    def test_too_big_for_a4(self):
        e = self.errs(tpl(width_mm=250, elements=[]))
        self.assertIn("не помещается", e[0])


class RenderTest(SimpleTestCase):
    def test_tag(self):
        html = render_tag_html(TEMPLATE, PRODUCT)
        self.assertIn(f"69{NNBSP}166 x 6", html)
        self.assertIn(f"414{NNBSP}996 ₸", html)
        self.assertIn("Барлық бөліп төлеу нұсқалары", html)
        self.assertIn("<svg", html)
        self.assertIn("width:85mm;height:67mm", html)
        self.assertIn("left:20mm;top:6mm;width:45mm;height:9mm", html)
        self.assertIn("border-radius:50%", html)

    def test_escapes_text(self):
        html = render_tag_html(TEMPLATE, dict(PRODUCT, name="<b>x</b>"))
        self.assertNotIn("<b>x</b>", html)
        self.assertIn("&lt;b&gt;", html)

    def test_bad_color_not_injected(self):
        t = tpl()
        t["elements"][1]["fill"] = "red;background:url(http://evil)"
        self.assertNotIn("evil", render_tag_html(t, PRODUCT))

    def test_missing_field_renders_empty(self):
        p = {k: v for k, v in PRODUCT.items() if k != "installment"}
        self.assertIn("<span></span>", render_tag_html(TEMPLATE, p))

    def test_shrink(self):
        self.assertEqual(fit_font("Short", 7, 81, 4), 7)
        long = "Apple iPhone 18 Pro Max Burgundy, 256 GB, eSIM, титановый корпус, подарочная упаковка"
        self.assertLess(fit_font(long, 7, 81, 4), 7)
        html = render_tag_html(TEMPLATE, dict(PRODUCT, name=long))
        title = html.split('data-id="title"')[1].split(">")[0]
        self.assertNotIn("font-size:7pt", title)
        self.assertIn("font-size:", title)

    def test_document(self):
        html = render_document_html(TEMPLATE, [(PRODUCT, 10)])
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("@page { size: 210mm 297mm; margin: 0 }", html)
        self.assertIn("@font-face", html)
        self.assertEqual(html.count('<section class="sheet">'), 2)
        self.assertEqual(html.count('class="tag"'), 10)
        self.assertIn('class="cut"', html)

    def test_document_no_cut_marks(self):
        html = render_document_html(TEMPLATE, [(PRODUCT, 2), (dict(PRODUCT, name="Другой"), 1)], cut_marks=False)
        self.assertNotIn('class="cut"', html)
        self.assertEqual(html.count('class="tag"'), 3)
        self.assertIn("Другой", html)

    def test_rect_stroke(self):
        t = tpl()
        t["elements"][1].update(stroke="#8b2fc9", stroke_width="0.5mm")
        self.assertIn("border:0.5mm solid #8b2fc9", render_tag_html(t, PRODUCT))
        t["elements"][1].pop("stroke_width")
        self.assertIn("border:0.3mm solid #8b2fc9", render_tag_html(t, PRODUCT))

    def test_decoration(self):
        t = tpl()
        t["elements"][4]["decoration"] = "line-through"
        html = render_tag_html(t, PRODUCT)
        price = html.split('data-id="price"')[1].split(">")[0]
        self.assertIn("text-decoration:line-through", price)
        t["elements"][4]["decoration"] = "x;color:red"
        self.assertNotIn("text-decoration", render_tag_html(t, PRODUCT))

    def test_static_template(self):
        t = tpl(elements=[{"id": "b", "type": "text", "x": 0, "y": 0, "w": 20, "h": 4, "template": "Trade-In"}])
        self.assertIn("<span>Trade-In</span>", render_tag_html(t, PRODUCT))

    def test_image_sources(self):
        t = tpl(elements=[
            {"id": "a", "type": "image", "x": 0, "y": 0, "w": 5, "h": 5, "src": "http://169.254.169.254/x.png"},
            {"id": "b", "type": "image", "x": 0, "y": 0, "w": 5, "h": 5, "src": "../../manage.py"},
            {"id": "c", "type": "image", "x": 0, "y": 0, "w": 5, "h": 5, "src": "data:image/png;base64,iVBORw0KGgo="},
        ])
        html = render_tag_html(t, PRODUCT)
        self.assertNotIn("169.254", html)
        self.assertNotIn("manage", html)
        self.assertIn('src="data:image/png;base64,iVBORw0KGgo="', html)

    def test_document_bad_page(self):
        with self.assertRaises(ValueError):
            render_document_html(TEMPLATE, [(PRODUCT, 1)], page="A3")


class TagCacheTest(SimpleTestCase):
    def setUp(self):
        tag_cache.clear()

    def test_hit(self):
        a = render_tag_html(TEMPLATE, PRODUCT)
        b = render_tag_html(tpl(), dict(PRODUCT))  # равные копии -> тот же ключ
        self.assertEqual(a, b)
        self.assertEqual((tag_cache.hits, tag_cache.misses), (1, 1))

    def test_miss_on_change(self):
        render_tag_html(TEMPLATE, PRODUCT)
        render_tag_html(tpl(version=2), PRODUCT)
        render_tag_html(TEMPLATE, dict(PRODUCT, price_with_tariff=1))
        self.assertEqual((tag_cache.hits, tag_cache.misses), (0, 3))

    def test_document_renders_each_product_once(self):
        other = dict(PRODUCT, id="x", name="Другой")
        render_document_html(TEMPLATE, [(PRODUCT, 5), (other, 5)])
        render_document_html(TEMPLATE, [(PRODUCT, 5), (other, 5)])
        self.assertEqual((tag_cache.hits, tag_cache.misses), (2, 2))

    def test_limit(self):
        c = TagCache(limit=2)
        for k in "abc":
            c.put(k, k)
        self.assertIsNone(c.get("a"))
        self.assertEqual(c.get("c"), "c")
        self.assertEqual(len(c.data), 2)


class PdfTest(SimpleTestCase):
    def pdf(self, copies):
        return PdfReader(io.BytesIO(html_to_pdf(render_document_html(TEMPLATE, [(PRODUCT, copies)]))))

    def test_30_tags_4_pages(self):
        r = self.pdf(30)
        self.assertEqual(len(r.pages), 4)
        box = r.pages[0].mediabox
        self.assertAlmostEqual(float(box.width), 595.3, delta=1)
        self.assertAlmostEqual(float(box.height), 841.9, delta=1)

    def test_one_tag_and_text(self):
        r = self.pdf(1)
        self.assertEqual(len(r.pages), 1)
        text = r.pages[0].extract_text()
        self.assertIn("₸", text)
        self.assertIn("Барлық", text)

    def test_other_thread(self):
        out = []
        t = threading.Thread(target=lambda: out.append(html_to_pdf("<p>x</p>")))
        t.start()
        t.join()
        self.assertTrue(out[0].startswith(b"%PDF"))

    def test_no_event_loop_left(self):
        # иначе Django в этом потоке ругается SynchronousOnlyOperation на запросы к БД
        html_to_pdf("<p>x</p>")
        with self.assertRaises(RuntimeError):
            asyncio.get_running_loop()


class PdfChunksTest(SimpleTestCase):
    def items(self, n):
        return [(dict(PRODUCT, id=f"p{i}", name=f"Товар номер {i}"), 1) for i in range(n)]

    def test_split(self):
        html = render_document_html(TEMPLATE, self.items(30))  # 4 листа
        parts = split_document(html, 3)
        self.assertEqual([p.count('<section class="sheet">') for p in parts], [2, 2])
        self.assertTrue(all(p.startswith("<!DOCTYPE html>") and "@font-face" in p for p in parts))
        self.assertEqual(sum(p.count('class="slot"') for p in parts), 30)

    def test_parallel_keeps_page_order(self):
        html = render_document_html(TEMPLATE, self.items(30))
        with mock.patch.object(pdfmod, "CHUNK_FROM", 8), mock.patch.object(pdfmod, "MAX_PARALLEL", 4),                 mock.patch.object(pdfmod, "_render_parallel", wraps=pdfmod._render_parallel) as par:
            r = PdfReader(io.BytesIO(html_to_pdf(html)))
        par.assert_called_once()
        self.assertEqual(par.call_args.args[1], 4)
        self.assertEqual(len(r.pages), 4)
        for page, first in zip(r.pages, (0, 8, 16, 24)):
            self.assertIn(f"Товар номер {first}", page.extract_text())

    def test_small_document_not_split(self):
        with mock.patch.object(pdfmod, "_render_parallel") as par:
            html_to_pdf(render_document_html(TEMPLATE, self.items(10)))
        par.assert_not_called()


from core.services.lint import apply_fixes, autofix, contrast, lint_template  # noqa: E402

# чистый ценник 60x40: lint не должен найти ничего
CLEAN = {
    "slug": "clean", "name": "Чистый", "width_mm": 60, "height_mm": 40, "background": "#ffffff",
    "elements": [
        {"id": "title", "type": "text", "x": 3, "y": 3, "w": 35, "h": 9, "bind": "name",
         "font_size": 8, "color": "#111111", "fit": "shrink"},
        {"id": "kz", "type": "text", "x": 3, "y": 13, "w": 35, "h": 4, "template": "Бағасы / Цена",
         "font_size": 7, "color": "#111111"},
        {"id": "price", "type": "text", "x": 3, "y": 20, "w": 35, "h": 12,
         "template": "{price_with_tariff|money} {currency|symbol}", "font_size": 16, "weight": 700,
         "color": "#111111", "fit": "shrink"},
        {"id": "qr", "type": "qr", "x": 41, "y": 3, "w": 16, "h": 16, "bind": "qr_data"},
    ],
}


def clean(**el_changes):
    import copy
    t = copy.deepcopy(CLEAN)
    for eid, ch in el_changes.items():
        next(e for e in t["elements"] if e["id"] == eid).update(ch)
    return t


def codes(result):
    return [i["code"] for i in result["issues"]]


class LintTest(SimpleTestCase):
    def test_clean_template_scores_100(self):
        r = lint_template(CLEAN)
        self.assertEqual(r["issues"], [])
        self.assertEqual((r["score"], r["grade"]), (100, "A"))

    def test_qr_too_small_and_fix(self):
        t = clean(qr={"w": 12, "h": 12})
        r = lint_template(t)
        issue = next(i for i in r["issues"] if i["code"] == "qr_too_small")
        self.assertEqual(issue["level"], "error")
        self.assertIn("12 мм", issue["message"])
        self.assertEqual((issue["fix"]["w"], issue["fix"]["h"]), (15, 15))
        self.assertNotIn("qr_too_small", codes(lint_template(apply_fixes(t, r["issues"]))))

    def test_qr_quiet_zone_neighbour(self):
        r = lint_template(clean(title={"w": 38.5}))  # до QR 0.5 мм
        self.assertIn("qr_quiet_zone", codes(r))

    def test_qr_quiet_zone_plate_flush_fix_grows_plate(self):
        t = clean()
        t["background"] = "#e0245e"
        t["elements"].insert(3, {"id": "plate", "type": "rect", "x": 41, "y": 3, "w": 16, "h": 16, "fill": "#ffffff"})
        for e in t["elements"][:3]:
            e["color"] = "#ffffff"
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "qr_quiet_zone")
        self.assertEqual(issue["fix"]["element_id"], "plate")
        self.assertEqual(issue["fix"]["w"], 18)
        self.assertNotIn("qr_quiet_zone", codes(lint_template(apply_fixes(t, [issue]))))

    def test_qr_on_dark_background(self):
        t = clean()
        t["background"] = "#111111"
        r = lint_template(t)
        self.assertTrue(any(i["code"] == "qr_quiet_zone" and i["level"] == "error" for i in r["issues"]))

    def test_price_font_small(self):
        t = clean(price={"font_size": 8, "fit": None})
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "price_font_small")
        self.assertEqual(issue["fix"]["font_size"], 10)

    def test_old_price_is_not_price(self):
        t = clean(price={"font_size": 8, "fit": None, "decoration": "line-through"})
        self.assertNotIn("price_font_small", codes(lint_template(t)))

    def test_text_font_small(self):
        r = lint_template(clean(kz={"font_size": 4}))
        issue = next(i for i in r["issues"] if i["code"] == "text_font_small")
        self.assertEqual((issue["level"], issue["fix"]["font_size"]), ("warning", 6))

    def test_low_contrast_and_fix(self):
        t = clean(kz={"color": "#bbbbbb"})
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "low_contrast")
        self.assertEqual(issue["fix"]["color"], "#000000")
        self.assertNotIn("low_contrast", codes(lint_template(apply_fixes(t, [issue]))))

    def test_low_contrast_fix_keeps_light_text_light(self):
        t = clean(kz={"color": "#ffd6e3"})
        t["background"] = "#e0245e"
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "low_contrast" and i["element_id"] == "kz")
        self.assertEqual(issue["fix"]["color"], "#ffffff")

    def test_contrast_uses_plate_under_text(self):
        t = clean(kz={"color": "#ffffff"})
        t["elements"].insert(1, {"id": "bar", "type": "rect", "x": 3, "y": 13, "w": 35, "h": 4, "fill": "#8b2fc9"})
        self.assertNotIn("low_contrast", codes(lint_template(t)))

    def test_large_text_lower_threshold(self):
        self.assertAlmostEqual(contrast((0, 0, 0), (255, 255, 255)), 21, places=1)
        t = clean(price={"color": "#888888"})  # 3.5:1, цена 16pt bold = крупный текст
        self.assertNotIn("low_contrast", codes(lint_template(t)))
        self.assertIn("low_contrast", codes(lint_template(clean(kz={"color": "#888888"}))))

    def test_overlap_text_qr_and_fix(self):
        t = clean(title={"w": 45})
        r = lint_template(t)
        issue = next(i for i in r["issues"] if i["code"] == "overlap")
        self.assertEqual(issue["level"], "error")
        self.assertEqual(issue["fix"]["element_id"], "title")
        self.assertEqual(issue["fix"]["w"], 37)
        self.assertNotIn("overlap", codes(lint_template(apply_fixes(t, r["issues"]))))

    def test_overlap_text_text_warning(self):
        r = lint_template(clean(kz={"y": 10}))
        self.assertTrue(any(i["code"] == "overlap" and i["level"] == "warning" for i in r["issues"]))

    def test_out_of_bounds_fix_clamps(self):
        t = clean(price={"x": 30})
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "out_of_bounds")
        self.assertEqual(issue["fix"]["x"], 25)

    def test_cut_margin_insets(self):
        t = clean(title={"x": 0.5, "y": 0.5, "w": 37.5})
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "cut_margin")
        self.assertEqual((issue["fix"]["x"], issue["fix"]["y"], issue["fix"]["w"]), (1.5, 1.5, 36.5))

    def test_rect_on_edge_is_not_cut_margin(self):
        t = clean()
        t["elements"].insert(0, {"id": "stripe", "type": "rect", "x": 0, "y": 0, "w": 2, "h": 40, "fill": "#eeeeee"})
        self.assertEqual(lint_template(t)["issues"], [])

    def test_no_kazakh_text(self):
        r = lint_template(clean(kz={"template": "Цена"}))
        issue = next(i for i in r["issues"] if i["code"] == "no_kazakh_text")
        self.assertEqual(issue["level"], "warning")
        self.assertIn("государственном языке", issue["message"])

    def test_text_overflow(self):
        t = clean(kz={"template": "Барлық бөліп төлеу нұсқалары және тарифтер", "h": 3})
        issue = next(i for i in lint_template(t)["issues"] if i["code"] == "text_overflow")
        self.assertEqual(issue["fix"], {"op": "set", "element_id": "kz", "fit": "shrink"})
        hopeless = clean(kz={"template": "Б" * 300, "fit": "shrink"})
        self.assertIsNone(next(i for i in lint_template(hopeless)["issues"] if i["code"] == "text_overflow")["fix"])

    def test_uses_given_product(self):
        long = dict(PRODUCT, name="Очень длинное название товара " * 6)
        t = clean(title={"fit": None})
        self.assertNotIn("text_overflow", codes(lint_template(t, PRODUCT)))
        self.assertIn("text_overflow", codes(lint_template(t, long)))

    def test_score_and_grade(self):
        r = lint_template(clean(qr={"w": 12, "h": 12}, kz={"template": "Цена"}))
        self.assertEqual(r["score"], 100 - 15 - 6)
        self.assertEqual(r["grade"], "B")

    def test_apply_fixes_does_not_mutate_and_skips_unfixable(self):
        t = clean(qr={"w": 12, "h": 12})
        issues = lint_template(t)["issues"] + [{"code": "x", "fix": None}, {"code": "y", "fix": {"op": "set", "element_id": "nope", "w": 1}}]
        fixed = apply_fixes(t, issues)
        self.assertEqual(t["elements"][3]["w"], 12)
        self.assertEqual(fixed["elements"][3]["w"], 15)

    def test_autofix_library_sale_red(self):
        import json
        from pathlib import Path
        t = json.loads((Path(__file__).resolve().parents[1] / "templates_library" / "sale-red.json").read_text("utf-8"))
        fixed, r = autofix(t)
        self.assertGreaterEqual(r["score"], lint_template(t)["score"])
        self.assertNotIn("qr_too_small", codes(r))
        self.assertNotIn("qr_quiet_zone", codes(r))
        self.assertEqual(validate_template(fixed), [])


from types import SimpleNamespace  # noqa: E402

from core.services import ai  # noqa: E402


def reply(obj, stop="end_turn"):
    text = obj if isinstance(obj, str) else "```json\n" + __import__("json").dumps(obj, ensure_ascii=False) + "\n```"
    return SimpleNamespace(stop_reason=stop, content=[SimpleNamespace(type="thinking", thinking=""),
                                                      SimpleNamespace(type="text", text=text)],
                           usage=SimpleNamespace(input_tokens=100, output_tokens=50))


class FakeClient:
    """Отдаёт заготовленные ответы по очереди и запоминает запросы."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.calls = []
        self.messages = self

    def create(self, **kw):
        self.calls.append(copy.deepcopy(kw))
        return self.replies.pop(0)


import copy  # noqa: E402


class AITest(SimpleTestCase):
    def test_status_without_key(self):
        with mock.patch.dict("os.environ", {}, clear=True):
            self.assertEqual(ai.status()["enabled"], False)
            with self.assertRaises(ai.AIUnavailable):
                ai.generate_template("ценник")

    def test_key_from_pricetags_env_only(self):
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "claude-code"}, clear=True):
            self.assertFalse(ai.enabled())
        with mock.patch.dict("os.environ", {"ANTHROPIC_API_KEY": "claude-code", "PRICETAGS_AI_KEY": "ours"}, clear=True):
            self.assertTrue(ai.enabled())
            self.assertEqual(ai._client().api_key, "ours")

    def test_clean_on_first_try(self):
        c = FakeClient(reply(CLEAN))
        r = ai.generate_template("ценник", client=c)
        self.assertEqual((r["iterations"], r["lint"]["score"]), (1, 100))
        self.assertEqual(r["template"], CLEAN)
        self.assertEqual(c.calls[0]["model"], ai.MODEL)
        self.assertIn("Бағасы", c.calls[0]["system"])
        self.assertIn("full-installment", c.calls[0]["system"])

    def test_fix_loop_sends_problems_back(self):
        bad = clean(qr={"w": 12, "h": 12})
        broken = copy.deepcopy(CLEAN)
        broken["elements"][0]["type"] = "star"
        c = FakeClient(reply("Вот шаблон: не JSON"), reply(broken), reply(bad))
        r = ai.generate_template("ценник", client=c, max_iter=3)
        self.assertEqual(r["iterations"], 3)
        self.assertEqual(len(c.calls), 3)
        second, third = c.calls[1]["messages"][-1]["content"], c.calls[2]["messages"][-1]["content"]
        self.assertIn("не разобрать как JSON", second)
        self.assertIn("неизвестный type", third)
        self.assertEqual([e["iteration"] for e in r["steps"]], [1, 2, 3, "autofix"])
        self.assertEqual(r["steps"][2]["issues"], ["qr_too_small"])
        # log: строки для модалки редактора
        self.assertTrue(all(isinstance(line, str) for line in r["log"]))
        self.assertEqual(r["log"][0], "Итерация 1: ответ не JSON")
        self.assertTrue(r["log"][-1].startswith("Автоисправление: 85 -> 100"))
        self.assertTrue(any(line.startswith("Самопроверка 3: B 85/100, qr_too_small") for line in r["log"]))
        # третья попытка с маленьким QR дочинена autofix
        self.assertEqual(r["lint"]["score"], 100)
        self.assertEqual(r["template"]["elements"][3]["w"], 15)

    def test_lint_issue_triggers_retry(self):
        c = FakeClient(reply(clean(kz={"template": "Цена"})), reply(CLEAN))
        r = ai.generate_template("ценник", client=c)
        self.assertEqual(r["iterations"], 2)
        self.assertIn("no_kazakh_text", c.calls[1]["messages"][-1]["content"])
        self.assertEqual(c.calls[1]["messages"][1]["role"], "assistant")

    def test_gives_up_after_max_iter(self):
        broken = {"slug": "x"}
        c = FakeClient(*[reply(broken)] * 3)
        with self.assertRaises(ai.AIError):
            ai.generate_template("ценник", client=c)
        self.assertEqual(len(c.calls), 3)

    def test_refusal(self):
        with self.assertRaises(ai.AIError):
            ai.generate_template("ценник", client=FakeClient(reply("", stop="refusal")))

    def test_image_block(self):
        png = b"\x89PNG\r\n\x1a\n" + b"0" * 10
        c = FakeClient(reply(CLEAN))
        ai.generate_template(None, png, client=c)
        block = c.calls[0]["messages"][0]["content"][0]
        self.assertEqual((block["type"], block["source"]["media_type"]), ("image", "image/png"))
        pdf = ai._media(b"%PDF-1.7")
        self.assertEqual(pdf, ("document", "application/pdf"))
        with self.assertRaises(ValueError):
            ai._media(b"hello")

    def test_needs_prompt_or_image(self):
        with self.assertRaises(ValueError):
            ai.generate_template(None, None, client=FakeClient())
