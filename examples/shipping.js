export function shippingFee(weight, distance) {
  if (weight <= 0) {
    return 0;
  }
  if (distance <= 0) {
    return 0;
  }
  return weight * distance;
}

export function hasTracking(trackingId) {
  return trackingId === null ? false : true;
}

export function packedWeight(weights) {
  let total = 0;
  for (const weight of weights) {
    if (weight <= 0) {
      continue;
    } else {
      total += weight;
    }
  }
  return total;
}

export function handlingFee(fees) {
  let total = 0;
  for (const fee of fees) {
    total += fee;
    continue;
  }
  return total;
}

export function finalPrice(base, tax) {
  return base + tax;
}
