"""Синхронизация товаров с учётной системой (выгрузка 1С: JSON или CSV)."""
import csv
import io
import math
import re

from django.core.validators import validate_slug
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction

from core.models import Product
from core.pricing import PRICE_FIELDS, last_prints, prices

NUMBER = re.compile(r"^-?\d+([.,]\d+)?$")


def decode(raw):
    if isinstance(raw, str):
        return raw
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1251")  # 1С по умолчанию выгружает в windows-1251


def number(v):
    """"414 996" / "414 996,50" -> 414996 / 414996.5; не число -> как есть."""
    s = re.sub(r"[\s  ]", "", v)
    if not NUMBER.match(s):
        return v
    f = float(s.replace(",", "."))
    return int(f) if f.is_integer() else f


def parse_csv(text):
    sample = text[:2048]
    delim = ";" if sample.count(";") >= sample.count(",") else ","
    rows = []
    for rec in csv.DictReader(io.StringIO(text), delimiter=delim):
        row = {}
        for key, val in rec.items():
            if key is None or val is None or not val.strip():
                continue  # пустая ячейка: поле не трогаем
            val = val.strip() if key.strip() in ("id", "name", "qr_data", "currency") else number(val.strip())
            *path, last = key.strip().split(".")
            node = row
            for part in path:
                node = node.setdefault(part, {})
            node[last] = val
        rows.append(row)
    return rows


def merge(old, new):
    out = dict(old)
    for k, v in new.items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def money(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v >= 0


def check(rows, existing):
    errors = []
    if not isinstance(rows, list):
        return ["ожидается JSON-массив товаров или CSV"]
    seen = set()
    for i, row in enumerate(rows):
        where = f"rows[{i}]"
        if not isinstance(row, dict):
            errors.append(f"{where}: должен быть объектом")
            continue
        pid = str(row.get("id") or "")
        try:
            validate_slug(pid)
        except DjangoValidationError:
            errors.append(f"{where}: id обязателен, только латиница, цифры, - и _")
            continue
        where = f"rows[{i}] ({pid})"
        if pid in seen:
            errors.append(f"{where}: id повторяется")
        seen.add(pid)
        if pid not in existing and not row.get("name"):
            errors.append(f"{where}: новому товару нужен name")
        for k in ("price_with_tariff", "price_without_tariff"):
            if k not in row:
                continue
            if not isinstance(row[k], (int, float)) or isinstance(row[k], bool):
                errors.append(f"{where}: {k} не число: {row[k]!r}")
            elif not money(row[k]):
                errors.append(f"{where}: {k} должна быть не меньше 0: {row[k]!r}")
        inst = row.get("installment")
        if inst is not None and not (isinstance(inst, dict) and all(money(v) for v in inst.values())):
            errors.append(f"{where}: installment должен быть объектом с неотрицательными числами")
    return errors


def apply(rows):
    """Upsert по id. Возвращает (result, errors); при ошибках ничего не пишет."""
    ids = [str(r.get("id")) for r in rows if isinstance(r, dict)] if isinstance(rows, list) else []
    existing = Product.objects.in_bulk(ids)
    errors = check(rows, existing)
    if errors:
        return None, errors

    printed = last_prints(set(ids))
    created, updated, changed = [], [], []
    for row in rows:
        pid = str(row["id"])
        p = existing.get(pid)
        if p is None:
            data = {"currency": "KZT", **row, "id": pid}
            created.append(Product(id=pid, name=data["name"], currency=data["currency"],
                                   qr_data=data.get("qr_data", ""), data=data))
            continue
        data = merge(p.data, row)
        if data == p.data:
            continue
        old, new = prices(p.data), prices(data)
        diff = [k for k in PRICE_FIELDS if old[k] != new[k]]
        if diff:
            info = printed.get(pid)
            changed.append({"product": pid, "name": data.get("name", p.name), "old": old, "new": new, "changed": diff,
                            # сколько ценников с прежней ценой уже висит в салонах
                            "printed_copies": info["copies"] if info and info["old"] != new else 0})
        p.data, p.name = data, data.get("name", p.name)
        p.currency, p.qr_data = data.get("currency", p.currency), data.get("qr_data", p.qr_data)
        updated.append(p)

    with transaction.atomic():
        Product.objects.bulk_create(created)
        Product.objects.bulk_update(updated, ["name", "currency", "qr_data", "data"])
    return {"created": len(created), "updated": len(updated),
            "unchanged": len(rows) - len(created) - len(updated), "price_changed": changed}, []
