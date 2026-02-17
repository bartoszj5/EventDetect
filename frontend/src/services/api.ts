
import axios, { AxiosHeaders } from "axios";

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

const extractApiErrorMessage = (payload: unknown): string | null => {
  if (typeof payload === "string") {
    return payload;
  }

  if (Array.isArray(payload)) {
    const parts = payload
      .map((item) => extractApiErrorMessage(item))
      .filter((message): message is string => Boolean(message));
    return parts.length > 0 ? parts.join("; ") : null;
  }

  if (payload && typeof payload === "object") {
    const record = payload as Record<string, unknown>;

    if (typeof record.message === "string") {
      return record.message;
    }

    if (record.detail !== undefined) {
      const detailMessage = extractApiErrorMessage(record.detail);
      if (detailMessage) {
        return detailMessage;
      }
    }

    if (typeof record.msg === "string") {
      if (Array.isArray(record.loc)) {
        const location = record.loc
          .map((segment) => String(segment))
          .join(".");
        return `${location}: ${record.msg}`;
      }
      return record.msg;
    }
  }

  return null;
};

export interface Rule {
  id: number;
  name: string;
  object_category: string;
  camera_id: string;
  time_start: string;
  time_end: string;
  min_confidence: number;
  min_objects: number;
  is_active: boolean;
  created_at: string;
  updated_at?: string;
}

export interface RuleCreate {
  name: string;
  object_category: string;
  camera_id: string;
  time_start: string;
  time_end: string;
  min_confidence?: number;
  min_objects?: number;
  is_active?: boolean;
}

export interface RuleUpdate {
  name?: string;
  object_category?: string;
  camera_id?: string;
  time_start?: string;
  time_end?: string;
  min_confidence?: number;
  min_objects?: number;
  is_active?: boolean;
}

export interface Event {
  id: number;
  timestamp: string;
  object_class: string;
  camera_id: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  details?: Record<string, any>;
}

export interface EventCountResponse {
  total: number;
}

export interface CameraStatus {
  status: "online" | "offline" | "error" | "unknown";
  camera_id: string;
  camera_url: string;
  message: string;
}

export interface CameraSnapshot {
  success: boolean;
  image: string;
  timestamp: string;
  camera_id?: string;
  camera_name?: string;
}

export interface DetectionZone {
  points: Array<{ x: number; y: number }>;
}

export interface Camera {
  id: number;
  camera_id: string;
  name: string;
  url: string;
  model: string;
  detection_zones?: DetectionZone[];
  is_active: boolean;
  created_at: string;
  updated_at?: string;
}

export interface CameraCreate {
  camera_id: string;
  name: string;
  url: string;
  model?: string;
  is_active?: boolean;
}

export interface CameraUpdate {
  camera_id?: string;
  name?: string;
  url?: string;
  model?: string;
  detection_zones?: DetectionZone[];
  is_active?: boolean;
}

export interface NotificationSettings {
  id: number;
  email: string;
  is_enabled: boolean;
  email_enabled: boolean;
  discord_enabled: boolean;
  discord_webhook_url?: string;
}

export interface NotificationSettingsUpdate {
  email?: string;
  is_enabled?: boolean;
  email_enabled?: boolean;
  discord_enabled?: boolean;
  discord_webhook_url?: string;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
}

export interface UsernameUpdateResponse extends LoginResponse {
  username: string;
}

export interface MessageResponse {
  message: string;
}

export interface UserLogin {
  username: string;
  password: string;
}

export interface AccountProfile {
  username: string;
}

export const rulesAPI = {
  getAll: async (): Promise<Rule[]> => {
    const response = await api.get("/api/rules");
    return response.data;
  },

  getById: async (id: number): Promise<Rule> => {
    const response = await api.get(`/api/rules/${id}`);
    return response.data;
  },

  create: async (rule: RuleCreate): Promise<Rule> => {
    const response = await api.post("/api/rules", rule);
    return response.data;
  },

  update: async (id: number, rule: RuleUpdate): Promise<Rule> => {
    const response = await api.put(`/api/rules/${id}`, rule);
    return response.data;
  },

  delete: async (id: number): Promise<void> => {
    await api.delete(`/api/rules/${id}`);
  },
};

export const notificationsAPI = {
  get: async (): Promise<NotificationSettings> => {
    const response = await api.get("/api/notification-settings");
    return response.data;
  },

  update: async (settings: NotificationSettingsUpdate): Promise<NotificationSettings> => {
    const response = await api.post("/api/notification-settings", settings);
    return response.data;
  },
};

export const eventsAPI = {
  getRecent: async (limit: number = 20, skip: number = 0): Promise<Event[]> => {
    const response = await api.get(`/api/events?limit=${limit}&skip=${skip}`);
    return response.data;
  },

  getCount: async (): Promise<number> => {
    const response = await api.get<EventCountResponse>("/api/events/count");
    return response.data.total;
  },

  getById: async (id: number): Promise<Event> => {
    const response = await api.get(`/api/events/${id}`);
    return response.data;
  },
};

export const healthAPI = {
  check: async (): Promise<{ status: string; service: string }> => {
    const response = await api.get("/health");
    return response.data;
  },
};

export const cameraAPI = {
  getStatus: async (): Promise<CameraStatus> => {
    const response = await api.get("/api/camera/status");
    return response.data;
  },

  getSnapshot: async (): Promise<CameraSnapshot> => {
    const response = await api.get("/api/camera/snapshot");
    return response.data;
  },

  getStatusById: async (cameraId: string): Promise<CameraStatus> => {
    const response = await api.get(`/api/cameras/${cameraId}/status`);
    return response.data;
  },

  getSnapshotById: async (cameraId: string): Promise<CameraSnapshot> => {
    const response = await api.get(`/api/cameras/${cameraId}/snapshot`);
    return response.data;
  },

  getStreamUrl: (cameraId: string): string => {
    return `${API_BASE_URL}/api/cameras/${cameraId}/stream`;
  },

  getFrameUrl: (cameraId: string): string => {
    return `${API_BASE_URL}/api/cameras/${cameraId}/frame`;
  },
};

export const camerasAPI = {
  getAll: async (): Promise<Camera[]> => {
    const response = await api.get("/api/cameras");
    return response.data;
  },

  getActive: async (): Promise<Camera[]> => {
    const response = await api.get("/api/cameras/active");
    return response.data;
  },

  getById: async (id: string): Promise<Camera> => {
    const response = await api.get(`/api/cameras/${id}`);
    return response.data;
  },

  create: async (camera: CameraCreate): Promise<Camera> => {
    const response = await api.post("/api/cameras", camera);
    return response.data;
  },

  update: async (id: string, camera: CameraUpdate): Promise<Camera> => {
    const response = await api.put(`/api/cameras/${id}`, camera);
    return response.data;
  },

  delete: async (id: string): Promise<void> => {
    await api.delete(`/api/cameras/${id}`);
  },

  getDetectionZones: async (cameraId: string): Promise<{ camera_id: string; detection_zones: DetectionZone[] }> => {
    const response = await api.get(`/api/cameras/${cameraId}/detection-zones`);
    return response.data;
  },

  updateDetectionZones: async (cameraId: string, zones: DetectionZone[]): Promise<{ success: boolean; camera_id: string; detection_zones: DetectionZone[] }> => {
    const response = await api.put(`/api/cameras/${cameraId}/detection-zones`, { detection_zones: zones });
    return response.data;
  },
};

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("auth_token");

  if (token) {
    config.headers = AxiosHeaders.from(config.headers);
    config.headers.set("Authorization", `Bearer ${token}`);
  }

  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    console.error("API Error:", error);

    if (error.response) {
      const message =
        extractApiErrorMessage(error.response.data) ||
        `Request failed with status code ${error.response.status}`;
      throw new Error(message);
    } else if (error.request) {
      throw new Error("No connection to server");
    } else {
      throw new Error("Request configuration error");
    }
  }
);

export const authAPI = {
  login: async (username: string, password: string): Promise<LoginResponse> => {
    const response = await api.post("/api/login", {
      username,
      password,
    });
    return response.data;
  },

  getProfile: async (): Promise<AccountProfile> => {
    const response = await api.get("/api/account");
    return response.data;
  },

  changeUsername: async (
    newUsername: string,
    currentPassword: string
  ): Promise<UsernameUpdateResponse> => {
    const response = await api.put("/api/account/username", {
      new_username: newUsername,
      current_password: currentPassword,
    });
    return response.data;
  },

  changePassword: async (
    currentPassword: string,
    newPassword: string
  ): Promise<MessageResponse> => {
    const response = await api.put("/api/account/password", {
      current_password: currentPassword,
      new_password: newPassword,
    });
    return response.data;
  },
};

export default api;



