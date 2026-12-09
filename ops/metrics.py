from django.http import HttpResponse

from core.services.render import tag_cache
from ops import stats


def fmt(v):
    return "NaN" if v is None else repr(float(v)) if isinstance(v, float) else str(v)


def metric(lines, name, kind, help_, samples):
    """samples: [(labels dict, value)]."""
    lines += [f"# HELP {name} {help_}", f"# TYPE {name} {kind}"]
    for labels, v in samples:
        lab = ",".join(f'{k}="{val}"' for k, val in labels.items())
        lines.append(f"{name}{{{lab}}} {fmt(v)}" if lab else f"{name} {fmt(v)}")


def render_metrics():
    lines = []
    metric(lines, "pricetags_tags_printed_total", "counter", "Напечатано ценников (готовые задания).",
           [({}, stats.tags_printed())])
    metric(lines, "pricetags_jobs_total", "counter", "Задания печати по статусам.",
           [({"status": s}, n) for s, n in stats.jobs_by_status().items()])
    r = stats.render_seconds()
    name = "pricetags_render_seconds"
    metric(lines, name, "summary", "Время рендера PDF задания, с.",
           [({"quantile": str(q)}, v) for q, v in r["quantiles"].items()])
    lines += [f"{name}_sum {fmt(float(r['sum']))}", f"{name}_count {r['count']}"]
    if (q := stats.queue_depth()) is not None:
        metric(lines, "pricetags_queue_depth", "gauge", "Задач в очереди Celery (Redis).", [({}, q)])
    if (s := stats.stale()) is not None:
        metric(lines, "pricetags_stale_products", "gauge", "Товары, у которых цена изменилась после печати.",
               [({}, s["products"])])
        metric(lines, "pricetags_stale_tags", "gauge", "Ценники с устаревшей ценой на полках.", [({}, s["tags"])])
    metric(lines, "pricetags_tag_cache_hits_total", "counter", "Попадания в кэш ценников (этот процесс).",
           [({}, tag_cache.hits)])
    metric(lines, "pricetags_tag_cache_misses_total", "counter", "Промахи кэша ценников (этот процесс).",
           [({}, tag_cache.misses)])
    return "\n".join(lines) + "\n"


def metrics(request):
    return HttpResponse(render_metrics(), content_type="text/plain; version=0.0.4; charset=utf-8")
