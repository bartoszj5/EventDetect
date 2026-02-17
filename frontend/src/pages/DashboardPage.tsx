import React, { useState, useEffect } from 'react';
import EventListComponent from '../components/EventListComponent';
import { healthAPI, rulesAPI, eventsAPI, camerasAPI } from '../services/api';
import websocketService from '../services/websocket';
import { statsService } from '../services/StatsService';
import type { DailyStats, ObjectStats, CameraStats } from '../services/StatsService';
import DashboardCharts from '../components/DashboardCharts';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { Activity, Camera, ClipboardList, Zap, CheckCircle2, XCircle, Loader2 } from 'lucide-react';

const DashboardPage: React.FC = () => {
  const [systemStatus, setSystemStatus] = useState<{
    status: string;
    service: string;
  } | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [activeCamerasCount, setActiveCamerasCount] = useState<number | null>(null);
  const [activeRulesCount, setActiveRulesCount] = useState<number | null>(null);
  const [todayEventsCount, setTodayEventsCount] = useState<number | null>(null);

  const [dailyStats, setDailyStats] = useState<DailyStats[]>([]);
  const [objectStats, setObjectStats] = useState<ObjectStats[]>([]);
  const [cameraStats, setCameraStats] = useState<CameraStats[]>([]);
  const [statsLoading, setStatsLoading] = useState(true);

  useEffect(() => {
    const checkSystemHealth = async () => {
      try {
        const status = await healthAPI.check();
        setSystemStatus(status);
      } catch (error) {
        console.error('Error while checking system status:', error);
        setSystemStatus({ status: 'error', service: 'unknown' });
      } finally {
        setStatusLoading(false);
      }
    };

    checkSystemHealth();

    const unsubscribeStatusUpdate = websocketService.onStatusUpdate((statusUpdate) => {
      setSystemStatus(statusUpdate);
      setStatusLoading(false);
    });

    return () => {
      unsubscribeStatusUpdate();
    };
  }, []);

  useEffect(() => {
    const fetchInitialData = async () => {
      try {
        setStatsLoading(true);
        const [rules, events, cameras] = await Promise.all([
          rulesAPI.getAll(),
          eventsAPI.getRecent(1000),
          camerasAPI.getAll()
        ]);

        setActiveCamerasCount(cameras.filter((c) => c.is_active).length);
        setActiveRulesCount(rules.filter((r) => r.is_active).length);

        const now = new Date();
        const startOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 0, 0, 0, 0);
        const endOfDay = new Date(now.getFullYear(), now.getMonth(), now.getDate(), 23, 59, 59, 999);
        const todayCount = events.filter(e => {
          const ts = new Date(e.timestamp);
          return ts >= startOfDay && ts <= endOfDay;
        }).length;
        setTodayEventsCount(todayCount);

        setDailyStats(statsService.getEventsOverTime(events));
        setObjectStats(statsService.getTopObjects(events));
        setCameraStats(statsService.getCameraActivity(events));

      } catch (error) {
        console.error("Error loading dashboard data:", error);
        setActiveCamerasCount(null);
        setActiveRulesCount(null);
        setTodayEventsCount(null);
      } finally {
        setStatsLoading(false);
      }
    };

    fetchInitialData();

    const unsubscribeRuleUpdate = websocketService.onRuleUpdate((ruleUpdate) => {
      if (ruleUpdate.action === 'create') {
        setActiveRulesCount(prev => prev !== null ? prev + (ruleUpdate.rule.is_active ? 1 : 0) : null);
      } else if (ruleUpdate.action === 'update') {
        setActiveRulesCount(prev => {
          if (prev === null) return null;
          fetchInitialData();
          return prev;
        });
      } else if (ruleUpdate.action === 'delete') {
        setActiveRulesCount(prev => prev !== null ? Math.max(0, prev - (ruleUpdate.rule.is_active ? 1 : 0)) : null);
      }
    });

    const unsubscribeCameraUpdate = websocketService.onCameraUpdate(() => {
      fetchInitialData();
    });

    const unsubscribeEventUpdate = websocketService.onEventUpdate((eventUpdate) => {
      const eventDate = new Date(eventUpdate.timestamp);
      const today = new Date();
      const isToday = eventDate.toDateString() === today.toDateString();

      if (isToday) {
        setTodayEventsCount(prev => prev !== null ? prev + 1 : null);
      }

    });

    return () => {
      unsubscribeRuleUpdate();
      unsubscribeCameraUpdate();
      unsubscribeEventUpdate();
    };
  }, []);

  const getStatusBadge = () => {
    if (statusLoading) {
      return (
        <Badge variant="secondary" className="gap-1">
          <Loader2 className="h-3 w-3 animate-spin" />
          Checking...
        </Badge>
      );
    }

    if (!systemStatus || systemStatus.status === 'error') {
      return (
        <Badge variant="destructive" className="gap-1">
          <XCircle className="h-3 w-3" />
          Connection error
        </Badge>
      );
    }

    return (
      <Badge variant="success" className="gap-1 bg-green-600 hover:bg-green-700">
        <CheckCircle2 className="h-3 w-3" />
        System operational
      </Badge>
    );
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">Dashboard</h1>
          <p className="text-gray-500 dark:text-gray-400">
            Real-time event monitoring
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500 dark:text-gray-400">System status:</span>
          {getStatusBadge()}
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active cameras</CardTitle>
            <Camera className="h-4 w-4 text-gray-500 dark:text-gray-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{activeCamerasCount === null ? '-' : activeCamerasCount}</div>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Connected video sources
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Active rules</CardTitle>
            <ClipboardList className="h-4 w-4 text-gray-500 dark:text-gray-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{activeRulesCount === null ? '-' : activeRulesCount}</div>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Configured detection rules
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
            <CardTitle className="text-sm font-medium">Events today</CardTitle>
            <Activity className="h-4 w-4 text-gray-500 dark:text-gray-400" />
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{todayEventsCount === null ? '-' : todayEventsCount}</div>
            <p className="text-xs text-gray-500 dark:text-gray-400">
              Detected incidents since midnight
            </p>
          </CardContent>
        </Card>
      </div>

      <DashboardCharts
        dailyStats={dailyStats}
        objectStats={objectStats}
        cameraStats={cameraStats}
        loading={statsLoading}
      />

      <Card className="h-full">
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Zap className="h-5 w-5 text-yellow-500" />
            Latest events
          </CardTitle>
          <CardDescription>
            Latest detected incidents
          </CardDescription>
        </CardHeader>
        <CardContent>
          <EventListComponent limit={5} />
        </CardContent>
      </Card>
    </div>
  );
};

export default DashboardPage;




