"""Prepare a warehouse restock order from a day's deliveries and sales."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class Movement:
    reference: str
    sku: str
    delta: int


def closing_stock(
    opening_stock: Mapping[str, int], movements: Iterable[Movement]
) -> dict[str, int]:
    """Apply movements in arrival order without changing the opening stock."""
    x = dict(opening_stock)
    for sku, quantity in x.items():
        if quantity < 0:
            raise ValueError(f"Negative opening stock for {sku}")

    seen = {}
    for movement in movements:
        # A scanner may resend the same event after losing its connection.
        if movement.reference in seen:
            if seen[movement.reference] != movement:
                raise ValueError(f"Conflicting movement {movement.reference}")
            continue

        if movement.sku not in x:
            raise KeyError(movement.sku)
        n = x[movement.sku] + movement.delta
        if n < 0:
            raise ValueError(f"Insufficient stock for {movement.sku}")
        x[movement.sku] = n
        seen[movement.reference] = movement

    return x


def restock_order(
    opening_stock: Mapping[str, int],
    movements: Iterable[Movement],
    *,
    minimum_stock: int,
    pack_size: int = 1,
) -> list[tuple[str, int]]:
    """Order whole packs, listing larger orders first and breaking ties by SKU."""
    if minimum_stock < 0:
        raise ValueError("Minimum stock cannot be negative")
    if pack_size < 1:
        raise ValueError("Pack size must be positive")

    stock = closing_stock(opening_stock, movements)
    rows = []
    for sku, quantity in stock.items():
        if quantity >= minimum_stock:
            continue
        shortage = minimum_stock - quantity
        packs = (shortage + pack_size - 1) // pack_size
        rows.append((sku, packs * pack_size))

    return sorted(rows, key=lambda row: (-row[1], row[0]))


if __name__ == "__main__":
    inventory = {"PENCIL": 12, "PAPER": 8, "PEN": 3, "TAPE": 10}
    events = [
        Movement("sale-01", "PENCIL", -5),
        Movement("sale-01", "PENCIL", -5),
        Movement("sale-02", "PEN", -3),
        Movement("delivery-01", "TAPE", 4),
    ]
    for sku, units in restock_order(inventory, events, minimum_stock=10, pack_size=4):
        print(f"{sku}  {units} units")
