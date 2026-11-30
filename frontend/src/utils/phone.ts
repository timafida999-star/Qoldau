const KZ_DIGITS = 11;

/** Formats typed input as a Kazakhstan number: +7 7XX XXX XX XX. A leading 8 becomes +7. */
export function formatPhoneInput(raw: string): string {
  let digits = raw.replace(/\D/g, "");
  if (!digits) return "";
  if (digits.startsWith("8")) digits = `7${digits.slice(1)}`;
  if (!digits.startsWith("7")) digits = `7${digits}`;
  const rest = digits.slice(1, KZ_DIGITS);
  const groups = [rest.slice(0, 3), rest.slice(3, 6), rest.slice(6, 8), rest.slice(8, 10)].filter(Boolean);
  return ["+7", ...groups].join(" ");
}

export function isCompletePhone(value: string): boolean {
  return value.replace(/\D/g, "").length === KZ_DIGITS;
}

export function phoneHref(phone: string): string {
  const digits = phone.replace(/\D/g, "");
  if (digits.length === KZ_DIGITS && (digits.startsWith("7") || digits.startsWith("8"))) {
    return `tel:+7${digits.slice(1)}`;
  }
  return `tel:${phone.replace(/[^\d+]/g, "")}`;
}
