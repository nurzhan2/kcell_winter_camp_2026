"""Нагрузочный тест очереди печати.
python e2e/load.py [--jobs 20] [--tags 50] [--concurrency 5] [--base URL] [--template full-installment] [--dry-run]
Только stdlib. Результат: таблица в консоль и e2e/load_result.json.
"""
import argparse
import json
import random
import statistics
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
DONE = {"done", "finished", "success", "ready", "completed"}
FAIL = {"failed", "error"}


class Http:
    def __init__(self, base):
        self.base = base.rstrip("/")

    def call(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read() or b"null")
        except urllib.error.HTTPError as e:
            return e.code, None


class FakeApi:
    """Имитация сервера: очередь с ограниченным числом воркеров и случайной задержкой."""

    def __init__(self, fail=0.0, seed=1):
        self.fail = fail
        self.rnd = random.Random(seed)
        self.jobs = {}
        self.n = 0

    def call(self, method, path, body=None):
        if path == "/api/products/":
            return 200, [{"id": f"p{i}"} for i in range(6)]
        if method == "POST":
            self.n += 1
            tags = sum(i["copies"] for i in body["items"])
            ready = time.time() + self.rnd.uniform(0.2, 1.5) + tags * 0.01
            self.jobs[str(self.n)] = (ready, tags, self.rnd.random() < self.fail)
            return 202, {"id": str(self.n), "status": "queued"}
        ready, tags, bad = self.jobs[path.strip("/").split("/")[-1]]
        if time.time() < ready:
            return 200, {"status": "running"}
        if bad:
            return 200, {"status": "failed"}
        return 200, {"status": "done", "tags": tags, "pages": -(-tags // 8), "duration_ms": 100}


def make_items(ids, tags):
    """Раскидывает tags копий по товарам (не больше 1 позиции на товар)."""
    base, extra = divmod(tags, len(ids))
    return [{"product": p, "copies": base + (i < extra)} for i, p in enumerate(ids) if base + (i < extra)]


def run_job(api, n, body, timeout, interval):
    t0 = time.time()
    code, res = api.call("POST", "/api/print-jobs/", body)
    if code not in (200, 201, 202) or not res:
        return {"n": n, "ok": False, "error": f"submit HTTP {code}", "sec": time.time() - t0}
    while time.time() - t0 < timeout:
        code, st = api.call("GET", f"/api/print-jobs/{res['id']}/")
        s = (st or {}).get("status")
        if code == 200 and s in DONE:
            return {"n": n, "ok": True, "sec": time.time() - t0, "pages": st.get("pages") or 0,
                    "tags": st.get("tags") or sum(i["copies"] for i in body["items"])}
        if code != 200 or s in FAIL:
            return {"n": n, "ok": False, "error": s or f"poll HTTP {code}", "sec": time.time() - t0}
        time.sleep(interval)
    return {"n": n, "ok": False, "error": "timeout", "sec": time.time() - t0}


def pct(vals, q):
    if not vals:
        return 0.0
    v = sorted(vals)
    return v[min(len(v) - 1, round(q * (len(v) - 1)))]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--jobs", type=int, default=20)
    a.add_argument("--tags", type=int, default=50, help="ценников в одном задании")
    a.add_argument("--concurrency", type=int, default=5)
    a.add_argument("--base", default="http://127.0.0.1:8000")
    a.add_argument("--template", default="full-installment")
    a.add_argument("--dry-fail", type=float, default=0.0, help="доля упавших заданий в --dry-run")
    a.add_argument("--timeout", type=float, default=300, help="сек на одно задание")
    a.add_argument("--dry-run", action="store_true", help="мок вместо сервера")
    a.add_argument("--out", default=str(Path(__file__).with_name("load_result.json")))
    args = a.parse_args()

    api = FakeApi(args.dry_fail) if args.dry_run else Http(args.base)
    interval = 0.05 if args.dry_run else 0.5
    code, prods = api.call("GET", "/api/products/")
    if code != 200:
        sys.exit(f"GET /api/products/ -> HTTP {code}. Сервер запущен? (или --dry-run)")
    prods = prods if isinstance(prods, list) else prods.get("results", [])
    if not prods:
        sys.exit("нет товаров")
    ids = [p["id"] for p in prods]
    body = {"template": args.template, "items": make_items(ids, args.tags),
            "page": "A4", "margin_mm": 8, "gap_mm": 2, "cut_marks": True}

    t0 = time.time()
    with ThreadPoolExecutor(args.concurrency) as ex:
        res = list(ex.map(lambda n: run_job(api, n, body, args.timeout, interval), range(args.jobs)))
    total = time.time() - t0

    ok = [r for r in res if r["ok"]]
    times = [r["sec"] for r in ok]
    tags = sum(r["tags"] for r in ok)
    errors = {}
    for r in res:
        if not r["ok"]:
            errors[r["error"]] = errors.get(r["error"], 0) + 1
    out = {
        "mode": "dry-run" if args.dry_run else args.base,
        "jobs": args.jobs, "tags_per_job": args.tags, "concurrency": args.concurrency,
        "jobs_ok": len(ok), "tags": tags, "pages": sum(r["pages"] for r in ok),
        "total_sec": round(total, 2), "tags_per_sec": round(tags / total, 1) if total else 0,
        "p50_sec": round(pct(times, .5), 2), "p95_sec": round(pct(times, .95), 2),
        "mean_sec": round(statistics.fmean(times), 2) if times else 0,
        "errors": sum(errors.values()), "error_kinds": errors,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = [("Режим", out["mode"]), ("Заданий (ок/всего)", f"{len(ok)}/{args.jobs}"),
            ("Всего ценников", tags), ("Страниц", out["pages"]), ("Общее время, с", out["total_sec"]),
            ("Ценников в секунду", out["tags_per_sec"]), ("p50 задания, с", out["p50_sec"]),
            ("p95 задания, с", out["p95_sec"]), ("Ошибки", f"{out['errors']} {errors or ''}".strip())]
    w = max(len(k) for k, _ in rows)
    for k, v in rows:
        print(f"{k:<{w}} | {v}")
    print(f"\nСохранено: {args.out}")
    sys.exit(1 if out["errors"] else 0)


if __name__ == "__main__":
    main()
