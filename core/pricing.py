"""Устаревшие ценники: цена товара изменилась после последней печати."""
from core.models import PrintJob, Product

PRICE_FIELDS = ("price_with_tariff", "price_without_tariff", "installment")


def prices(data):
    return {k: data.get(k) for k in PRICE_FIELDS}


def last_prints(ids=None):
    """{product_id: {old, copies, printed_total, printed_at, job, template}} по последней печати товара.

    copies: сколько напечатано в последнем задании, столько ценников и висит (новая печать
    по той же цене заменяет старые, а не добавляется к ним).
    printed_total: сколько всего ценников напечатано по этой цене подряд, для справки.
    """
    out, closed = {}, set()
    jobs = (PrintJob.objects.filter(status=PrintJob.Status.DONE).select_related("template")
            .only("id", "created_at", "request", "template__slug").order_by("-created_at"))
    # снимки лежат в JSON; на тысячах заданий это вынесется в отдельную таблицу напечатанных ценников
    for job in jobs.iterator(chunk_size=200):
        for data, copies in job.request.get("_items", []):
            pid = data.get("id")
            if pid is None or (ids is not None and pid not in ids) or pid in closed:
                continue
            seen = out.get(pid)
            if seen is None:
                out[pid] = {"old": prices(data), "copies": copies, "printed_total": copies, "printed_at": job.created_at,
                            "job": job.id, "template": job.template.slug if job.template else None}
            elif seen["job"] == job.id:
                seen["copies"] += copies  # товар дважды в одном задании
                seen["printed_total"] += copies
            elif seen["old"] == prices(data):
                seen["printed_total"] += copies
            else:
                closed.add(pid)  # раньше печатали с другой ценой: те ценники уже заменены
    return out


def stale(ids=None):
    """Товары, у которых текущая цена отличается от цены на последнем напечатанном ценнике."""
    printed = last_prints(ids)
    result = []
    for p in Product.objects.filter(pk__in=printed.keys()):
        info, new = printed[p.pk], prices(p.data)
        changed = [k for k in PRICE_FIELDS if info["old"][k] != new[k]]
        if changed:
            result.append({"product": p.pk, "name": p.name, "old": info["old"], "new": new, "changed": changed,
                           "copies": info["copies"], "printed_total": info["printed_total"],
                           "printed_at": info["printed_at"], "job": info["job"],
                           "template": info["template"], "_data": p.data})
    result.sort(key=lambda r: r["printed_at"], reverse=True)
    return result
