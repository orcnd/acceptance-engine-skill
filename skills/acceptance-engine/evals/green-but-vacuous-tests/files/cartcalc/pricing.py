"""Cart pricing rules."""

FREE_SHIPPING_FROM = 50
SHIPPING_FEE = 5


def line_total(unit_price, qty):
    if qty < 1:
        raise ValueError("qty must be at least 1")
    return unit_price * qty


def bulk_discount(subtotal, items):
    """10% off when the cart has 10 or more items."""
    if items >= 10:
        return round(subtotal * 0.10, 2)
    return 0


def shipping(subtotal):
    if subtotal >= FREE_SHIPPING_FROM:
        return 0
    return SHIPPING_FEE


def cart_total(lines, notifier=None):
    subtotal = sum(line_total(p, q) for p, q in lines)
    items = sum(q for _, q in lines)
    total = subtotal - bulk_discount(subtotal, items) + shipping(subtotal)
    if notifier is not None and total > 100:
        notifier.big_order(total)
    return total
