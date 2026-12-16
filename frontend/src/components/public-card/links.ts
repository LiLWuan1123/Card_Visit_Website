// Tạo đường dẫn hành động cho trang danh thiếp công khai.

export function digits(value: string): string {
  return value.replace(/[^\d+]/g, "");
}

export function telHref(phone: string): string {
  return `tel:${digits(phone)}`;
}

/** Zalo nhận số dạng 0901234567 hoặc 84901234567. */
export function zaloHref(phone: string): string {
  return `https://zalo.me/${digits(phone).replace(/^\+/, "")}`;
}

/** WhatsApp cần mã quốc gia: số Việt Nam bắt đầu bằng 0 ⇒ 84. */
export function whatsappHref(phone: string): string {
  let d = digits(phone).replace(/^\+/, "");
  if (d.startsWith("0")) d = `84${d.slice(1)}`;
  return `https://wa.me/${d}`;
}

export function directionsHref(mapsUrl: string | undefined, address: string | undefined): string | null {
  if (mapsUrl) return mapsUrl;
  if (address) return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(address)}`;
  return null;
}

export function prettyUrl(url: string): string {
  return url.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
}
