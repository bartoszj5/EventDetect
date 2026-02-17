
import { io, Socket } from 'socket.io-client';

export interface EventUpdate {
  id: number;
  object_class: string;
  camera_id: string;
  timestamp: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  details?: Record<string, any>;
}

export interface CameraUpdate {
  camera_id: string;
  name?: string;
  url?: string;
  model?: string;
  is_active?: boolean;
  updated_at?: string;
  created_at?: string;
  action?: string;
}

export interface RuleUpdate {
  action: 'create' | 'update' | 'delete';
  rule: {
    id: number;
    name: string;
    object_category: string;
    camera_id: string;
    time_start?: string;
    time_end?: string;
    min_confidence?: number;
    min_objects?: number;
    is_active: boolean;
    created_at?: string;
    updated_at?: string;
  };
}

export interface StatusUpdate {
  status: string;
  service: string;
}

export type EventUpdateCallback = (event: EventUpdate) => void;
export type CameraUpdateCallback = (camera: CameraUpdate) => void;
export type RuleUpdateCallback = (ruleUpdate: RuleUpdate) => void;
export type StatusUpdateCallback = (status: StatusUpdate) => void;

class WebSocketService {
  private socket: Socket | null = null;
  private reconnectAttempts = 0;
  private maxReconnectAttempts = 5;
  private reconnectDelay = 1000;

  private eventUpdateCallbacks: EventUpdateCallback[] = [];
  private cameraUpdateCallbacks: CameraUpdateCallback[] = [];
  private ruleUpdateCallbacks: RuleUpdateCallback[] = [];
  private statusUpdateCallbacks: StatusUpdateCallback[] = [];

  constructor() {
    this.connect();
  }

  private connect() {
    const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

    this.socket = io(API_BASE_URL, {
      transports: ['websocket', 'polling'],
      timeout: 20000,
      forceNew: true,
    });

    this.setupEventListeners();
  }

  private setupEventListeners() {
    if (!this.socket) return;

    this.socket.on('connect', () => {
      console.log('Connected to WebSocket server');
      this.reconnectAttempts = 0;
    });

    this.socket.on('disconnect', (reason) => {
      console.log('Disconnected from WebSocket server:', reason);

      if (reason === 'io server disconnect') {
        this.attemptReconnect();
      }
    });

    this.socket.on('connect_error', (error) => {
      console.error('Connection error WebSocket:', error);
      this.attemptReconnect();
    });

    this.socket.on('event_update', (data: EventUpdate) => {
      console.log('Received event update:', data);
      this.eventUpdateCallbacks.forEach(callback => callback(data));
    });

    this.socket.on('camera_status_update', (data: CameraUpdate) => {
      console.log('Received camera update:', data);
      this.cameraUpdateCallbacks.forEach(callback => callback(data));
    });

    this.socket.on('rule_update', (data: RuleUpdate) => {
      console.log('Received rule update:', data);
      this.ruleUpdateCallbacks.forEach(callback => callback(data));
    });

    this.socket.on('status_update', (data: StatusUpdate) => {
      console.log('Received system status update:', data);
      this.statusUpdateCallbacks.forEach(callback => callback(data));
    });
  }

  private attemptReconnect() {
    if (this.reconnectAttempts >= this.maxReconnectAttempts) {
      console.error('Maximum reconnect attempts reached');
      return;
    }

    this.reconnectAttempts++;
    const delay = this.reconnectDelay * Math.pow(2, this.reconnectAttempts - 1);

    console.log(`Reconnecting in ${delay}ms (attempt ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);

    setTimeout(() => {
      this.connect();
    }, delay);
  }

  onEventUpdate(callback: EventUpdateCallback) {
    this.eventUpdateCallbacks.push(callback);
    return () => {
      const index = this.eventUpdateCallbacks.indexOf(callback);
      if (index > -1) {
        this.eventUpdateCallbacks.splice(index, 1);
      }
    };
  }

  onCameraUpdate(callback: CameraUpdateCallback) {
    this.cameraUpdateCallbacks.push(callback);
    return () => {
      const index = this.cameraUpdateCallbacks.indexOf(callback);
      if (index > -1) {
        this.cameraUpdateCallbacks.splice(index, 1);
      }
    };
  }

  onRuleUpdate(callback: RuleUpdateCallback) {
    this.ruleUpdateCallbacks.push(callback);
    return () => {
      const index = this.ruleUpdateCallbacks.indexOf(callback);
      if (index > -1) {
        this.ruleUpdateCallbacks.splice(index, 1);
      }
    };
  }

  onStatusUpdate(callback: StatusUpdateCallback) {
    this.statusUpdateCallbacks.push(callback);
    return () => {
      const index = this.statusUpdateCallbacks.indexOf(callback);
      if (index > -1) {
        this.statusUpdateCallbacks.splice(index, 1);
      }
    };
  }

  isConnected(): boolean {
    return this.socket?.connected || false;
  }

  disconnect() {
    if (this.socket) {
      this.socket.disconnect();
      this.socket = null;
    }
  }

  reconnect() {
    this.disconnect();
    this.reconnectAttempts = 0;
    this.connect();
  }
}

const websocketService = new WebSocketService();

export default websocketService;




