
import React, { useState, useEffect, useRef, useCallback } from "react";
import { cameraAPI, camerasAPI } from "../services/api";
import type { Camera, CameraStatus, DetectionZone } from "../services/api";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import DetectionZoneEditor from "../components/DetectionZoneEditor";
import {
  Camera as CameraIcon,
  Video,
  RefreshCw,
  Info,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Loader2,
  Clock,
  MapPin
} from "lucide-react";

interface CameraSnapshot {
  success: boolean;
  image: string;
  timestamp: string;
  camera_id?: string;
  camera_name?: string;
}

const CameraPage: React.FC = () => {
  const [availableCameras, setAvailableCameras] = useState<Camera[]>([]);
  const [selectedCamera, setSelectedCamera] = useState<Camera | null>(null);
  const [camerasLoading, setCamerasLoading] = useState(true);

  const [cameraStatus, setCameraStatus] = useState<CameraStatus | null>(null);
  const [statusLoading, setStatusLoading] = useState(true);
  const [snapshot, setSnapshot] = useState<CameraSnapshot | null>(null);
  const [snapshotLoading, setSnapshotLoading] = useState(false);
  const [streamMode, setStreamMode] = useState<"snapshot" | "live">("snapshot");
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [refreshInterval, setRefreshInterval] = useState(5);
  const [liveFrameUrl, setLiveFrameUrl] = useState<string>("");
  const [liveStreamActive, setLiveStreamActive] = useState(false);
  const intervalRef = useRef<number | null>(null);
  const liveIntervalRef = useRef<number | null>(null);

  const [isEditingZones, setIsEditingZones] = useState(false);
  const [detectionZones, setDetectionZones] = useState<DetectionZone[]>([]);
  const [zonesLoading, setZonesLoading] = useState(false);
  const zonesLoadedRef = useRef(false);

  const loadCameras = useCallback(async () => {
    try {
      setCamerasLoading(true);
      const cameras = await camerasAPI.getActive();
      setAvailableCameras(cameras);
      setSelectedCamera((previousCamera) => {
        if (previousCamera || cameras.length === 0) {
          return previousCamera;
        }
        return cameras[0];
      });
    } catch (error) {
      console.error("Error while fetching cameras:", error);
    } finally {
      setCamerasLoading(false);
    }
  }, []);

  const checkCameraStatus = useCallback(async () => {
    if (!selectedCamera) return;

    try {
      setStatusLoading(true);
      const status = await cameraAPI.getStatusById(selectedCamera.camera_id);
      setCameraStatus(status);
    } catch (error) {
      console.error("Error while checking camera status:", error);
      setCameraStatus({
        status: "error",
        camera_id: selectedCamera.camera_id,
        camera_url: selectedCamera.url,
        message: "Connection error from API",
      });
    } finally {
      setStatusLoading(false);
    }
  }, [selectedCamera]);

  const takeSnapshot = useCallback(async () => {
    if (!selectedCamera) return;

    try {
      setSnapshotLoading(true);
      const snapshotData = await cameraAPI.getSnapshotById(selectedCamera.camera_id);
      setSnapshot(snapshotData);
    } catch (error) {
      console.error("Error while fetching snapshot:", error);
      setSnapshot({
        success: false,
        image: "",
        timestamp: new Date().toISOString(),
        camera_id: selectedCamera.camera_id,
        camera_name: selectedCamera.name,
      });
    } finally {
      setSnapshotLoading(false);
    }
  }, [selectedCamera]);

  const updateLiveFrame = useCallback(() => {
    if (!selectedCamera) return;

    const timestamp = Date.now();
    const frameUrl = cameraAPI.getFrameUrl(selectedCamera.camera_id) + `?t=${timestamp}`;
    setLiveFrameUrl(frameUrl);
  }, [selectedCamera]);

  const startLiveStream = useCallback(() => {
    if (cameraStatus?.status === "online") {
      setLiveStreamActive(true);
      updateLiveFrame();
      liveIntervalRef.current = setInterval(updateLiveFrame, 1000);
    }
  }, [cameraStatus?.status, updateLiveFrame]);

  const stopLiveStream = useCallback(() => {
    setLiveStreamActive(false);
    if (liveIntervalRef.current) {
      clearInterval(liveIntervalRef.current);
      liveIntervalRef.current = null;
    }
  }, []);

  const loadDetectionZones = useCallback(async () => {
    if (!selectedCamera) return;

    try {
      setZonesLoading(true);
      const zonesData = await camerasAPI.getDetectionZones(selectedCamera.camera_id);
      setDetectionZones(zonesData.detection_zones || []);
      zonesLoadedRef.current = true;
    } catch (error) {
      console.error("Error while loading detection zones:", error);
      setDetectionZones([]);
      zonesLoadedRef.current = false;
    } finally {
      setZonesLoading(false);
    }
  }, [selectedCamera]);

  const saveDetectionZones = useCallback(async () => {
    if (!selectedCamera) return;

    try {
      setZonesLoading(true);
      await camerasAPI.updateDetectionZones(selectedCamera.camera_id, detectionZones);
    } catch (error) {
      console.error("Error while saving detection zones:", error);
    } finally {
      setZonesLoading(false);
    }
  }, [detectionZones, selectedCamera]);

  useEffect(() => {
    if (autoRefresh && streamMode === "snapshot") {
      intervalRef.current = setInterval(takeSnapshot, refreshInterval * 1000);
    } else {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    }

    if (streamMode === "live") {
      startLiveStream();
    } else {
      stopLiveStream();
    }

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
      }
      if (liveIntervalRef.current) {
        clearInterval(liveIntervalRef.current);
      }
    };
  }, [autoRefresh, cameraStatus, refreshInterval, startLiveStream, stopLiveStream, streamMode, takeSnapshot]);

  useEffect(() => {
    loadCameras();
  }, [loadCameras]);

  useEffect(() => {
    if (selectedCamera) {
      checkCameraStatus();
      setSnapshot(null);
      setLiveFrameUrl("");
      stopLiveStream();
      loadDetectionZones();
      setIsEditingZones(false);
    }
  }, [checkCameraStatus, loadDetectionZones, selectedCamera, stopLiveStream]);

  useEffect(() => {
    if (!isEditingZones || !zonesLoadedRef.current || !selectedCamera) return;

    const timeoutId = setTimeout(() => {
      saveDetectionZones();
    }, 500);

    return () => clearTimeout(timeoutId);
  }, [detectionZones, isEditingZones, saveDetectionZones, selectedCamera]);

  const getStatusBadge = () => {
    if (statusLoading) {
      return (
        <Badge variant="outline" className="gap-1">
          <Loader2 className="h-3 w-3 animate-spin" />
          Checking...
        </Badge>
      );
    }

    if (!cameraStatus) {
      return (
        <Badge variant="destructive" className="gap-1">
          <AlertTriangle className="h-3 w-3" />
          Unknown
        </Badge>
      );
    }

    switch (cameraStatus.status) {
      case "online":
        return (
          <Badge variant="success" className="gap-1">
            <CheckCircle2 className="h-3 w-3" />
            Online
          </Badge>
        );
      case "offline":
        return (
          <Badge variant="warning" className="gap-1">
            <AlertTriangle className="h-3 w-3" />
            Offline
          </Badge>
        );
      case "error":
        return (
          <Badge variant="destructive" className="gap-1">
            <XCircle className="h-3 w-3" />
            Error
          </Badge>
        );
      default:
        return (
        <Badge variant="secondary" className="gap-1">
          <Info className="h-3 w-3" />
          Unknown
        </Badge>
      );
    }
  };

  if (camerasLoading) {
    return (
      <div className="flex justify-center items-center py-12">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 dark:text-blue-400" />
        <span className="ml-3 text-gray-600 dark:text-gray-300">Loading cameras...</span>
      </div>
    );
  }

  if (availableCameras.length === 0) {
    return (
      <div className="space-y-6">
        <Card>
          <CardContent className="flex flex-col items-center justify-center py-12">
            <Video className="h-16 w-16 text-gray-300 dark:text-gray-600 mb-4" />
            <h1 className="text-2xl font-bold text-gray-900 dark:text-white mb-2">No available cameras</h1>
            <p className="text-gray-600 dark:text-gray-300 mb-4 text-center">
              There are no active cameras in the system.
            </p>
            <p className="text-sm text-gray-500 dark:text-gray-400 text-center">
              Go to the "Cameras" tab to configure cameras.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
            Camera Preview
          </h1>
          <p className="text-gray-500 dark:text-gray-400">
            Live monitoring and camera management
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-sm text-gray-500 dark:text-gray-400">Status:</span>
          {getStatusBadge()}
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <CameraIcon className="h-5 w-5" />
            Camera selection
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col md:flex-row gap-4 items-end">
            <div className="w-full md:w-1/2">
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-2">
                Select camera:
              </label>
              <select
                value={selectedCamera?.camera_id || ""}
                onChange={(e) => {
                  const camera = availableCameras.find(c => c.camera_id === e.target.value);
                  if (camera) {
                    setSelectedCamera(camera);
                  }
                }}
                className="flex h-10 w-full items-center justify-between rounded-md border border-gray-200 bg-white px-3 py-2 text-sm ring-offset-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-gray-950 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-800 dark:bg-gray-950 dark:ring-offset-gray-950 dark:placeholder:text-gray-400 dark:focus:ring-gray-300"
              >
                {availableCameras.map((camera) => (
                  <option key={camera.camera_id} value={camera.camera_id}>
                    {camera.name} ({camera.camera_id})
                  </option>
                ))}
              </select>
            </div>
            <Button
              variant="outline"
              onClick={checkCameraStatus}
              disabled={statusLoading}
              className="w-full md:w-auto gap-2"
            >
              {statusLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}
              Refresh status
            </Button>
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle className="text-lg flex items-center gap-2">
            <Video className="h-5 w-5" />
            Preview mode
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex flex-col gap-6">
            <div className="flex space-x-4">
              <Button
                variant={streamMode === "snapshot" ? "default" : "outline"}
                onClick={() => setStreamMode("snapshot")}
                className="flex-1 sm:flex-none gap-2"
              >
                <CameraIcon className="h-4 w-4" />
                Snapshots
              </Button>
              <Button
                variant={streamMode === "live" ? "default" : "outline"}
                onClick={() => setStreamMode("live")}
                className="flex-1 sm:flex-none gap-2"
              >
                <Video className="h-4 w-4" />
                Live stream
              </Button>
            </div>

            {streamMode === "snapshot" && (
              <div className="flex flex-col sm:flex-row items-start sm:items-center gap-4 p-4 bg-gray-50 dark:bg-gray-900/50 rounded-lg border border-gray-100 dark:border-gray-800">
                <Button
                  onClick={takeSnapshot}
                  disabled={snapshotLoading || cameraStatus?.status !== "online" || !selectedCamera}
                  className="gap-2 w-full sm:w-auto bg-green-600 hover:bg-green-700 text-white"
                >
                  {snapshotLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <CameraIcon className="h-4 w-4" />}
                  {snapshotLoading ? "Loading..." : "Take snapshot"}
                </Button>

                <div className="flex items-center gap-4 w-full sm:w-auto">
                  <div className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      id="autoRefresh"
                      checked={autoRefresh}
                      onChange={(e) => setAutoRefresh(e.target.checked)}
                      className="h-4 w-4 text-blue-600 focus:ring-blue-500 border-gray-300 dark:border-gray-600 rounded bg-white dark:bg-gray-700"
                    />
                    <label htmlFor="autoRefresh" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                      Auto refresh
                    </label>
                  </div>

                  {autoRefresh && (
                    <div className="flex items-center gap-2 ml-auto sm:ml-0">
                      <Clock className="h-4 w-4 text-gray-500" />
                      <select
                        value={refreshInterval}
                        onChange={(e) => setRefreshInterval(Number(e.target.value))}
                        className="h-8 rounded-md border border-gray-200 bg-white px-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 dark:border-gray-800 dark:bg-gray-950"
                      >
                        <option value={1}>1s</option>
                        <option value={2}>2s</option>
                        <option value={5}>5s</option>
                        <option value={10}>10s</option>
                        <option value={30}>30s</option>
                      </select>
                    </div>
                  )}
                </div>
              </div>
            )}

            <div className="flex items-center gap-2 p-4 bg-gray-50 dark:bg-gray-900/50 rounded-lg border border-gray-100 dark:border-gray-800">
              <Button
                onClick={() => {
                  if (!snapshot?.success) {
                    takeSnapshot().then(() => setIsEditingZones(true));
                  } else {
                    setIsEditingZones(!isEditingZones);
                  }
                }}
                disabled={!selectedCamera || cameraStatus?.status !== "online" || zonesLoading}
                variant={isEditingZones ? "default" : "outline"}
                className="gap-2"
              >
                {zonesLoading ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <MapPin className="h-4 w-4" />
                )}
                {zonesLoading ? "Loading..." : isEditingZones ? "Exit zone editor" : "Define detection zones"}
                {detectionZones.length > 0 && !isEditingZones && !zonesLoading && (
                  <Badge variant="secondary" className="ml-1">
                    {detectionZones.length}
                  </Badge>
                )}
              </Button>
              {detectionZones.length > 0 && !isEditingZones && !zonesLoading && (
                <span className="text-sm text-gray-500 dark:text-gray-400">
                  {detectionZones.length} zone{detectionZones.length !== 1 ? "s" : ""} defined
                </span>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {isEditingZones && snapshot?.success && (
        <DetectionZoneEditor
          imageUrl={snapshot.image}
          zones={detectionZones}
          onZonesChange={setDetectionZones}
          onSave={saveDetectionZones}
          onCancel={() => {
            setIsEditingZones(false);
            loadDetectionZones();
          }}
        />
      )}

      {!isEditingZones && (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">Preview</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="border-2 border-dashed border-gray-200 dark:border-gray-700 rounded-lg p-4 sm:p-8 text-center min-h-[400px] flex items-center justify-center bg-gray-50 dark:bg-gray-900/20">
            {streamMode === "snapshot" ? (
              snapshot && snapshot.success ? (
                <div className="space-y-4 w-full">
                  <div className="relative inline-block max-w-full">
                    <img
                      src={snapshot.image}
                      alt="Camera snapshot"
                      className="max-w-full h-auto mx-auto rounded-lg shadow-lg border border-gray-200 dark:border-gray-700"
                      style={{ maxHeight: "600px" }}
                    />
                    <div className="absolute bottom-2 right-2 bg-black/60 text-white text-xs px-2 py-1 rounded backdrop-blur-sm">
                      {new Date(snapshot.timestamp).toLocaleTimeString()}
                    </div>
                  </div>
                  <p className="text-sm text-gray-500 dark:text-gray-400">
                    Last snapshot: {new Date(snapshot.timestamp).toLocaleString()}
                  </p>
                </div>
              ) : snapshotLoading ? (
                <div className="flex flex-col items-center">
                  <Loader2 className="h-12 w-12 animate-spin text-blue-500 mb-4" />
                  <p className="text-gray-500 dark:text-gray-400">Loading snapshot...</p>
                </div>
              ) : (
                <div className="flex flex-col items-center">
                  <CameraIcon className="h-16 w-16 text-gray-300 dark:text-gray-600 mb-4" />
                  <p className="text-gray-500 dark:text-gray-400 mb-2 font-medium">
                    Click "Take snapshot" to view camera image
                  </p>
                  {(!selectedCamera || cameraStatus?.status !== "online") && (
                    <p className="text-red-500 dark:text-red-400 text-sm flex items-center gap-1">
                      <AlertTriangle className="h-3 w-3" />
                      {!selectedCamera ? "Select camera" : "Camera must be online to take a snapshot"}
                    </p>
                  )}
                </div>
              )
            ) :
            selectedCamera && cameraStatus?.status === "online" ? (
              <div className="space-y-4 w-full">
                {liveStreamActive && liveFrameUrl ? (
                  <div className="relative inline-block max-w-full">
                    <img
                      src={liveFrameUrl}
                      alt="Live camera stream"
                      className="max-w-full h-auto mx-auto rounded-lg shadow-lg border border-gray-200 dark:border-gray-700"
                      style={{ maxHeight: "600px" }}
                      onError={() => {
                        console.error("Error loading live stream frame");
                        setTimeout(updateLiveFrame, 2000);
                      }}
                    />
                    <div className="absolute top-2 right-2 flex items-center gap-1 bg-red-600 text-white text-xs px-2 py-1 rounded animate-pulse">
                      <div className="w-2 h-2 bg-white rounded-full"></div>
                      LIVE
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col items-center">
                    <Loader2 className="h-12 w-12 animate-spin text-blue-500 mb-4" />
                    <p className="text-gray-500 dark:text-gray-400">
                      Starting live stream...
                    </p>
                  </div>
                )}
                <p className="text-sm text-gray-500 dark:text-gray-400">
                  Live stream from camera (refresh every second)
                </p>
              </div>
            ) : (
              <div className="flex flex-col items-center">
                <Video className="h-16 w-16 text-gray-300 dark:text-gray-600 mb-4" />
                <p className="text-gray-500 dark:text-gray-400 mb-2 font-medium">Live stream unavailable</p>
                <p className="text-red-500 dark:text-red-400 text-sm flex items-center gap-1">
                  <AlertTriangle className="h-3 w-3" />
                  {!selectedCamera ? "Select camera" : "Camera must be online to display stream"}
                </p>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
      )}

    </div>
  );
};

export default CameraPage;



