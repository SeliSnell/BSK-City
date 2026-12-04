import axios from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("bsk_token");
    const isPublicInvitationRequest =
      config.url?.startsWith("/auth/tenant-invitation/") ||
      config.url?.startsWith("/auth/organization-invitation/");
    if (token && !isPublicInvitationRequest) {
      config.headers.Authorization = `Token ${token}`;
    }
    const organizationId = localStorage.getItem("bsk_active_org_id");
    if (organizationId) config.headers["X-Organization-ID"] = organizationId;
    return config;
  },
  (error) => Promise.reject(error),
);

apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    const isPublicInvitationRequest =
      error.config?.url?.startsWith("/auth/tenant-invitation/") ||
      error.config?.url?.startsWith("/auth/organization-invitation/");
    if (error.response?.status === 401 && !isPublicInvitationRequest) {
      window.dispatchEvent(new CustomEvent("bsk:unauthorized"));
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }
    return Promise.reject({
      ...(error.response?.data || {}),
      status: error.response?.status,
      message: error.response?.data?.message || error.message || "A network or server error occurred.",
      errors: error.response?.data?.errors || {},
    });
  },
);

export default apiClient;
