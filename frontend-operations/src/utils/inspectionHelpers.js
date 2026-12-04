import apiClient from "../api/client";

export const inspectionTypes = [
  ["MOVE_IN", "Move-in"],
  ["ROUTINE", "Routine"],
  ["MOVE_OUT", "Move-out"],
  ["MAINTENANCE", "Maintenance"],
  ["OTHER", "Other"],
];

export const inspectionStatuses = [
  ["SCHEDULED", "Scheduled"],
  ["IN_PROGRESS", "In progress"],
  ["COMPLETED", "Completed"],
  ["CANCELLED", "Cancelled"],
];

export const conditionOptions = [
  ["NOT_INSPECTED", "Not inspected"],
  ["EXCELLENT", "Excellent"],
  ["GOOD", "Good"],
  ["FAIR", "Fair"],
  ["POOR", "Poor"],
  ["NOT_APPLICABLE", "Not applicable"],
];

export const meterTypes = [
  ["ELECTRICITY", "Electricity"],
  ["WATER", "Water"],
  ["GAS", "Gas"],
  ["OTHER", "Other"],
];

export function getApiErrorMessage(error, fallback) {
  const errors = error?.errors;
  if (typeof errors === "string") return errors;
  if (errors && typeof errors === "object") {
    const firstError = Object.values(errors)
      .flat(Infinity)
      .find((value) => typeof value === "string");
    if (firstError) return firstError;
  }
  return error?.message || fallback;
}

export async function getAllRecords(endpoint) {
  const records = [];
  let page = 1;
  let hasNextPage = true;
  while (hasNextPage) {
    const response = await apiClient.get(endpoint, {
      params: { page_size: 100, page },
    });
    const data = response?.data;
    records.push(...(Array.isArray(data) ? data : data?.results || []));
    hasNextPage = Boolean(data?.next);
    page += 1;
  }
  return records;
}

export function localDateValue() {
  const date = new Date();
  const month = String(date.getMonth() + 1).padStart(2, "0");
  const day = String(date.getDate()).padStart(2, "0");
  return `${date.getFullYear()}-${month}-${day}`;
}

export function formatDate(value) {
  if (!value) return "Not set";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(
    new Date(`${value}T00:00:00`),
  );
}
