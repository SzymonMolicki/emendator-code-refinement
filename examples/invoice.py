def line_total(price, quantity, discount):
    x = price * quantity
    return x - x * discount


def items_total(prices):
    total = 0
    for p in prices:
        total += p
    return total


def amount_due(total, paid):
    result = total - paid
    return result


def net_amount(gross, tax_rate):
    n = 1 + tax_rate
    tmp = gross / n
    return tmp


def late_fee(days, daily_rate):
    return days * daily_rate
