import axios from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  headers: { "Content-Type": "application/json" },
});

apiClient.interceptors.request.use((config) => {
  const isPublicInvitationRequest = config.url?.startsWith("/auth/tenant-invitation/");
  const token = localStorage.getItem("bsk_token");
  if (token && !isPublicInvitationRequest) {
    config.headers.Authorization = `Token ${token}`;
  }
  const organizationId = localStorage.getItem("bsk_active_org_id");
  if (organizationId) {
    config.headers["X-Organization-ID"] = organizationId;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response.data,
  (error) => {
    if (error.response?.status === 401) {
      window.dispatchEvent(new CustomEvent("bsk:unauthorized"));
    }
    return Promise.reject({
      ...(error.response?.data || {}),
      status: error.response?.status,
      message: error.response?.data?.message || error.message || "A network or server error occurred.",
    });
  },
);

export default apiClient;
