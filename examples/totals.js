export function totalPrice(prices) {
  let x=0;
  for (const p of prices) {
    x=x+p;
  }
  return x;
}
