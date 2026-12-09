SKIP = {"slug", "version", "updated_at"}


def changes(a, b, skip=()):
    """{поле: [было, стало]} для отличающихся ключей двух словарей."""
    return {k: [a.get(k), b.get(k)] for k in sorted(a.keys() | b.keys())
            if k not in skip and a.get(k) != b.get(k)}


def diff_templates(old, new):
    """Diff двух снапшотов шаблона: свойства шаблона и элементы по id."""
    def by_id(t):
        return {str(e.get("id", f"#{i}")): e for i, e in enumerate(t.get("elements") or [])}

    a, b = by_id(old), by_id(new)
    return {
        "props": changes(old, new, SKIP | {"elements"}),
        "added": [b[k] for k in b if k not in a],
        "removed": [a[k] for k in a if k not in b],
        "changed": [{"id": k, "fields": changes(a[k], b[k])} for k in a if k in b and a[k] != b[k]],
    }
