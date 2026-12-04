import apiClient from "../api/client";

export function getResponseData(response) {
  return response?.data;
}

export function getResponseResults(response) {
  const data = getResponseData(response);
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.results)) return data.results;
  return [];
}

export async function getAllRecords(endpoint) {
  const records = [];
  let page = 1;
  let hasNextPage = true;

  while (hasNextPage) {
    const response = await apiClient.get(endpoint, {
      params: { page_size: 100, page },
    });
    const data = getResponseData(response);
    records.push(...getResponseResults(response));
    hasNextPage = Boolean(data?.next);
    page += 1;
  }

  return records;
}

export function getApiErrorMessage(error, fallback) {
  const errors = error?.errors;
  if (typeof errors === "string") return errors;
  if (errors && typeof errors === "object") {
    const firstError = Object.values(errors).flat(Infinity).find(
      (value) => typeof value === "string"
    );
    if (firstError) return firstError;
  }
  return error?.message || fallback;
}

export function getStatusLabel(value) {
  return (value || "")
    .toLowerCase()
    .split("_")
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}
