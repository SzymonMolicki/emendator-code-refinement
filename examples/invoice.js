export function lineTotal(price, quantity, discount) {
  const x = price * quantity;
  return x - x * discount;
}

export function itemsTotal(prices) {
  let total = 0;
  for (const p of prices) {
    total += p;
  }
  return total;
}

export function amountDue(total, paid) {
  const result = total - paid;
  return result;
}

export function netAmount(gross, taxRate) {
  const n = 1 + taxRate;
  const tmp = gross / n;
  return tmp;
}

export function lateFee(days, dailyRate) {
  return days * dailyRate;
}
