def to_mm(value):
    """85 -> 85.0, "85mm" -> 85.0, "8.5cm" -> 85.0"""
    if isinstance(value, bool):
        raise ValueError(f"не размер: {value!r}")
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        raise ValueError(f"не размер: {value!r}")
    s = value.strip().lower().replace(",", ".")
    k = 1.0
    if s.endswith("mm"):
        s = s[:-2]
    elif s.endswith("cm"):
        s, k = s[:-2], 10.0
    try:
        return float(s) * k
    except ValueError:
        raise ValueError(f"не размер: {value!r}") from None
