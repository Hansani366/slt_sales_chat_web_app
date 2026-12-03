// Dates show as dd-mm-yyyy in the app.

export function ddmmyyyy(iso: string): string {
  const d = new Date(iso.length === 10 ? `${iso}T00:00:00` : iso);
  const dd = String(d.getDate()).padStart(2, "0");
  const mm = String(d.getMonth() + 1).padStart(2, "0");
  return `${dd}-${mm}-${d.getFullYear()}`;
}

export function dateTime(iso: string): string {
  const d = new Date(iso);
  return `${ddmmyyyy(iso)} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

export function sourceLabel(title: string, updatedAt: string): string {
  return `${title} (updated ${ddmmyyyy(updatedAt)})`;
}

export function usd(value: number): string {
  return `$${value.toFixed(value < 1 ? 4 : 2)}`;
}
