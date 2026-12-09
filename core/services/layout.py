import math
from dataclasses import dataclass, field


@dataclass
class Layout:
    cols: int
    rows: int
    per_page: int
    pages: int
    positions: list = field(default_factory=list)  # (page, x_mm, y_mm)


def compute_layout(tag_w, tag_h, count, page_w=210, page_h=297, margin=8, gap=2):
    avail_w = page_w - 2 * margin
    avail_h = page_h - 2 * margin
    cols = int((avail_w + gap) // (tag_w + gap))
    rows = int((avail_h + gap) // (tag_h + gap))
    if cols < 1 or rows < 1:
        raise ValueError(
            f"ценник {tag_w}x{tag_h} мм не помещается на лист {page_w}x{page_h} мм с полями {margin} мм")
    per_page = cols * rows
    pages = math.ceil(count / per_page)

    # сетку центрируем, чтобы поля по краям были одинаковые
    x0 = margin + (avail_w - (cols * tag_w + (cols - 1) * gap)) / 2
    y0 = margin + (avail_h - (rows * tag_h + (rows - 1) * gap)) / 2
    positions = []
    for i in range(count):
        page, k = divmod(i, per_page)
        r, c = divmod(k, cols)
        positions.append((page, round(x0 + c * (tag_w + gap), 3), round(y0 + r * (tag_h + gap), 3)))
    return Layout(cols, rows, per_page, pages, positions)
