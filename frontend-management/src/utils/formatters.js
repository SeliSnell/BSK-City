/**
 * Format currency in Ghana Cedi (GH₵)
 */
export function formatCurrency(amount, currency = "GHS") {
  if (amount === null || amount === undefined || isNaN(amount)) {
    return "GH₵ 0.00";
  }
  const numericAmount = Number(amount);
  const formatted = numericAmount.toLocaleString("en-GH", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return currency === "GHS" ? `GH₵ ${formatted}` : `${currency} ${formatted}`;
}

/**
 * Format ISO date string into readable format (e.g. 15 Jan 2026)
 */
export function formatDate(dateString) {
  if (!dateString) return "—";
  const date = new Date(dateString);
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/**
 * Format date with time
 */
export function formatDateTime(dateString) {
  if (!dateString) return "—";
  const date = new Date(dateString);
  return date.toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

