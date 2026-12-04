import axios from "axios";

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_URL || "/api/v1",
  headers: {
    "Content-Type": "application/json",
  },
});

// Request interceptor: attach token & active organization ID
apiClient.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem("bsk_token");
    const isPublicInvitationRequest = config.url?.startsWith("/auth/tenant-invitation/") ||
      config.url?.startsWith("/auth/organization-invitation/");
    if (token && !isPublicInvitationRequest) {
      config.headers.Authorization = `Token ${token}`;
    }

    const activeOrgId = localStorage.getItem("bsk_active_org_id");
    if (activeOrgId) {
      config.headers["X-Organization-ID"] = activeOrgId;
    }

    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: unpack standard envelope or handle errors
apiClient.interceptors.response.use(
  (response) => {
    // Return standard response body directly
    return response.data;
  },
  (error) => {
    const isPublicInvitationRequest =
      error.config?.url?.startsWith("/auth/tenant-invitation/") ||
      error.config?.url?.startsWith("/auth/organization-invitation/");
    if (error.response?.status === 401 && !isPublicInvitationRequest) {
      // Dispatch custom event for AuthContext to reset state
      window.dispatchEvent(new CustomEvent("bsk:unauthorized"));
      if (!window.location.pathname.startsWith("/login")) {
        window.location.href = "/login";
      }
    }

    // Standardize error payload
    const errorPayload = {
      ...(error.response?.data || {}),
      status: error.response?.status,
      message: error.response?.data?.message || error.message || "A network or server error occurred.",
      data: error.response?.data?.data || null,
      errors: error.response?.data?.errors || {},
    };

    return Promise.reject(errorPayload);
  }
);

export default apiClient;
