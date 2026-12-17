def shipping_fee(weight, distance):
    if weight <= 0:
        return 0
    if distance <= 0:
        return 0
    return weight * distance


def has_tracking(tracking_id):
    return False if tracking_id is None else True


def packed_weight(weights):
    total = 0
    for weight in weights:
        if weight <= 0:
            continue
        else:
            total += weight
    return total


def handling_fee(fees):
    total = 0
    for fee in fees:
        total += fee
        continue
    return total


def final_price(base, tax):
    return base + tax
