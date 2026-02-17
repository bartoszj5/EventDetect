import type { Event } from './api';

export interface DailyStats {
  date: string;
  count: number;
}

export interface ObjectStats {
  name: string;
  count: number;
  [key: string]: string | number;
}

export interface CameraStats {
  name: string;
  count: number;
  [key: string]: string | number;
}

export const statsService = {
  getEventsOverTime: (events: Event[]): DailyStats[] => {
    const stats: Record<string, number> = {};
    const now = new Date();

    for (let i = 6; i >= 0; i--) {
      const d = new Date(now);
      d.setDate(d.getDate() - i);
      const dateStr = d.toISOString().split('T')[0];
      stats[dateStr] = 0;
    }

    events.forEach(event => {
      const dateStr = new Date(event.timestamp).toISOString().split('T')[0];
      if (stats[dateStr] !== undefined) {
        stats[dateStr]++;
      }
    });

    return Object.entries(stats).map(([date, count]) => ({
      date,
      count
    }));
  },

  getTopObjects: (events: Event[]): ObjectStats[] => {
    const stats: Record<string, number> = {};

    events.forEach(event => {
      const objectClass = event.object_class || 'nieznany';
      stats[objectClass] = (stats[objectClass] || 0) + 1;
    });

    return Object.entries(stats)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 5);
  },

  getCameraActivity: (events: Event[]): CameraStats[] => {
    const stats: Record<string, number> = {};

    events.forEach(event => {
      const cameraId = event.camera_id || 'nieznana';
      stats[cameraId] = (stats[cameraId] || 0) + 1;
    });

    return Object.entries(stats)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count);
  }
};

