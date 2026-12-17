export function lineTotal(price: number, quantity: number, discount: number): number {
  const x = price * quantity;
  return x - x * discount;
}

export function itemsTotal(prices: number[]): number {
  let total = 0;
  for (const p of prices) {
    total += p;
  }
  return total;
}

export function amountDue(total: number, paid: number): number {
  const result = total - paid;
  return result;
}

export function netAmount(gross: number, taxRate: number): number {
  const n = 1 + taxRate;
  const tmp = gross / n;
  return tmp;
}

export function lateFee(days: number, dailyRate: number): number {
  return days * dailyRate;
}
