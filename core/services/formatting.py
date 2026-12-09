import re

NNBSP = " "  # узкий неразрывный пробел между разрядами
SYMBOLS = {"KZT": "₸", "RUB": "₽", "USD": "$", "EUR": "€"}
PLACEHOLDER = re.compile(r"\{([^{}|]+)((?:\|\w+)*)\}")


def resolve(product, path):
    cur = product
    for key in path.strip().split("."):
        if not isinstance(cur, dict) or key not in cur:
            raise KeyError(path)
        cur = cur[key]
    return cur


def money(v):
    return f"{round(float(v)):,}".replace(",", NNBSP)


def symbol(v):
    return SYMBOLS.get(str(v).upper(), str(v))


def upper(v):
    return str(v).upper()


FILTERS = {"money": money, "symbol": symbol, "upper": upper}


def placeholders(tpl):
    """[(path, [filters])] для каждого {path|f1|f2} в строке."""
    return [(m[1].strip(), [f for f in m[2].split("|") if f]) for m in PLACEHOLDER.finditer(tpl)]


def apply_filters(value, names):
    for name in names:
        if name not in FILTERS:
            raise ValueError(f"неизвестный фильтр: {name}")
        value = FILTERS[name](value)
    return value


def render_template_string(tpl, product):
    def sub(m):
        names = [f for f in m[2].split("|") if f]
        return str(apply_filters(resolve(product, m[1]), names))
    return PLACEHOLDER.sub(sub, tpl)
