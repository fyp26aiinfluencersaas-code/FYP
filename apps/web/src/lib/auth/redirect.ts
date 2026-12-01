/** Resolve redirects against this origin; backslashes and protocol-relative URLs are unsafe. */
export function safeNextPath(value: string | null, fallback = "/dashboard"): string {
  if (!value?.startsWith("/")) return fallback;
  try {
    const decoded = decodeURIComponent(value);
    if (decoded.startsWith("//") || /[\\\u0000-\u001f]/.test(decoded)) return fallback;
  } catch {
    return fallback;
  }
  return value;
}
