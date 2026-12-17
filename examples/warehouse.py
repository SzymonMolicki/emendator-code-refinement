def restock_cost(quantities, unit_price):
    x = 0
    for q in quantities:
        if q <= 0:
            continue
        else:
            x += q * unit_price
    return x


def reorder_quantity(stock, target, pack_size):
    if pack_size <= 0:
        return 0
    if stock >= target:
        return 0
    n = target - stock
    return n + (pack_size - n % pack_size) % pack_size


def is_listed(product):
    if product is None:
        return False
    return True


def free_slots(capacity, occupied):
    return capacity - occupied
