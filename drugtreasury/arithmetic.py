"""Shared exact arithmetic and identifier validation; portable to browser Python."""
import re
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def number(value, positive=False):
    if isinstance(value, (float, bool)):
        raise ValueError('Use decimal strings, not floats or booleans')
    try:
        result = Decimal(value)
    except (InvalidOperation, TypeError):
        raise ValueError('Invalid decimal') from None
    if not result.is_finite() or result < 0 or (positive and result == 0):
        raise ValueError('Expected finite nonnegative decimal')
    return result


def money(value):
    return number(value).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def ndc(value):
    value = str(value).strip()
    if re.fullmatch(r'\d{11}', value):
        return value
    parts = value.split('-')
    if tuple(map(len, parts)) not in ((4, 4, 2), (5, 3, 2), (5, 4, 1), (5, 4, 2)) or not all(p.isdigit() for p in parts):
        raise ValueError('NDC requires 11 digits or explicit 4-4-2/5-3-2/5-4-1 segments')
    return ''.join(p.zfill(n) for p, n in zip(parts, (5, 4, 2)))


def hcpcs(value):
    value = value.strip().upper()
    if not re.fullmatch(r'(?:[A-Z]\d{4}|\d{5})', value):
        raise ValueError('Invalid HCPCS')
    return value


