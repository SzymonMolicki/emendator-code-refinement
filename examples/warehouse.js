export function restockCost(quantities, unitPrice) {
  let x = 0;
  for (const q of quantities) {
    if (q <= 0) {
      continue;
    } else {
      x += q * unitPrice;
    }
  }
  return x;
}

export function reorderQuantity(stock, target, packSize) {
  if (packSize <= 0) {
    return 0;
  }
  if (stock >= target) {
    return 0;
  }
  const n = target - stock;
  return n + (packSize - n % packSize) % packSize;
}

export function isListed(product) {
  if (product === null) {
    return false;
  }
  return true;
}

export function freeSlots(capacity, occupied) {
  return capacity - occupied;
}
