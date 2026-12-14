const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (response.status === 204) return null;

  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : await response.text();

  if (!response.ok) {
    const detail = data?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : detail
          ? JSON.stringify(detail)
          : `Request failed (${response.status})`;
    throw new Error(message);
  }

  return data;
}

const json = (method, body) => ({
  method,
  body: JSON.stringify(body),
});

export const api = {
  listQuotes: () => request("/quotes/"),
  getQuote: (quoteNumber) =>
    request(`/quotes/${encodeURIComponent(quoteNumber)}`),
  createQuote: (payload) => request("/quotes/", json("POST", payload)),
  submitQuote: (quoteNumber) =>
    request(`/quotes/${encodeURIComponent(quoteNumber)}/send`, {
      method: "POST",
    }),

  getQuoteDetails: (quoteNumber) =>
    request(`/quotes/${encodeURIComponent(quoteNumber)}/details`),
  listQuoteLines: (quoteNumber) =>
    request(`/quotes/${encodeURIComponent(quoteNumber)}/lines`),
  previewQuoteLine: (quoteNumber, payload) =>
    request(
      `/quotes/${encodeURIComponent(quoteNumber)}/lines/preview`,
      json("POST", payload),
    ),
  createQuoteLine: (quoteNumber, payload) =>
    request(
      `/quotes/${encodeURIComponent(quoteNumber)}/lines`,
      json("POST", payload),
    ),
  updateQuoteLine: (lineId, payload) =>
    request(`/quote-lines/${lineId}`, json("PUT", payload)),
  deleteQuoteLine: (lineId) =>
    request(`/quote-lines/${lineId}`, { method: "DELETE" }),

  listRoles: () => request("/roles/"),
  createRole: (payload) => request("/roles/", json("POST", payload)),
  listEmployees: () => request("/employees/"),
  createEmployee: (payload) =>
    request("/employees/", json("POST", payload)),

  listTiers: () => request("/master-data/tiers"),
  listGeoLocations: () => request("/master-data/geo-locations"),
  listBusinessSections: () =>
    request("/master-data/business-sections"),
  getRateCard: ({
    businessSectionId,
    roleId,
    geoLocationId,
    tierId,
    year,
  }) => {
    const params = new URLSearchParams({
      business_section_id: businessSectionId,
      role_id: roleId,
      geo_location_id: geoLocationId,
      tier_id: tierId,
      year,
    });
    return request(`/rate-cards?${params}`);
  },
};
