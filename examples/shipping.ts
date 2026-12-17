export function shippingFee(weight: number, distance: number): number {
  if (weight <= 0) {
    return 0;
  }
  if (distance <= 0) {
    return 0;
  }
  return weight * distance;
}

export function hasTracking(trackingId: string | null): boolean {
  return trackingId === null ? false : true;
}

export function packedWeight(weights: number[]): number {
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

export function handlingFee(fees: number[]): number {
  let total = 0;
  for (const fee of fees) {
    total += fee;
    continue;
  }
  return total;
}

export function finalPrice(base: number, tax: number): number {
  return base + tax;
}
