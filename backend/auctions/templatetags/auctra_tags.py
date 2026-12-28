from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django import template

register = template.Library()


@register.filter
def money(value):
    """Format a PKR amount as e.g. 'Rs 2,450,000' (no decimals)."""
    try:
        amount = Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    except (InvalidOperation, TypeError, ValueError):
        return "Rs 0"
    if amount < 0:
        return f"-Rs {abs(amount):,}"
    return f"Rs {amount:,}"


@register.filter
def initials(name):
    parts = [p for p in str(name or "").replace("_", " ").split() if p]
    return "".join(p[0].upper() for p in parts[:2]) or "A"
