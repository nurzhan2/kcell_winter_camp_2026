from dataclasses import dataclass, field


@dataclass
class Layout:
    cols: int
    rows: int
    per_page: int
    pages: int
    positions: list = field(default_factory=list)


def compute_layout(tag_w, tag_h, count, page_w=210, page_h=297, margin=8, gap=2):
    raise NotImplementedError
