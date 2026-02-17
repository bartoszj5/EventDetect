
import React, { useState, useEffect } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { camerasAPI } from "../services/api";
import type { Camera } from "../services/api";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "../components/ui/Card";
import { Button } from "../components/ui/Button";
import { Badge } from "../components/ui/Badge";
import { Input } from "../components/ui/Input";
import {
  Camera as CameraIcon,
  Plus,
  Pencil,
  Trash2,
  Power,
  PowerOff,
  Save,
  X,
  Loader2,
  AlertTriangle,
  Search,
  CheckCircle2
} from "lucide-react";

const cameraSchema = z.object({
  camera_id: z.string().min(1, "Camera ID is required").max(50, "Camera ID cannot exceed 50 characters").regex(/^[a-zA-Z0-9_-]+$/, "Camera ID can contain only letters, digits, underscores and hyphens"),
  name: z.string().min(1, "Camera name is required").max(100, "Camera name cannot exceed 100 characters"),
  url: z.string().min(1, "Stream URL is required").max(500, "URL cannot exceed 500 characters").refine((url) => {
    try {
      new URL(url);
      return true;
    } catch {
      return url.startsWith('/') || url.startsWith('rtsp://') || url.startsWith('http://') || url.startsWith('https://');
    }
  }, "Provide a valid URL or stream path"),
  model: z.enum(["yolov8n.pt", "yolov8s.pt", "yolov8m.pt", "yolov8l.pt", "yolov8x.pt"]),
  is_active: z.boolean(),
});

type CameraFormData = z.infer<typeof cameraSchema>;

const CamerasPage: React.FC = () => {
  const [cameras, setCameras] = useState<Camera[]>([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editingCamera, setEditingCamera] = useState<Camera | null>(null);
  const [searchTerm, setSearchTerm] = useState("");

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
    reset,
  } = useForm<CameraFormData>({
    resolver: zodResolver(cameraSchema),
    defaultValues: {
      camera_id: "",
      name: "",
      url: "",
      model: "yolov8n.pt",
      is_active: true,
    },
  });

  const availableModels = [
    { filename: "yolov8n.pt", name: "YOLOv8 Nano (Fastest)" },
    { filename: "yolov8s.pt", name: "YOLOv8 Small (Balanced)" },
    { filename: "yolov8m.pt", name: "YOLOv8 Medium (More accurate)" },
    { filename: "yolov8l.pt", name: "YOLOv8 Large (Highly accurate)" },
    { filename: "yolov8x.pt", name: "YOLOv8 XLarge (Most accurate)" },
  ];

  const loadCameras = async () => {
    try {
      setLoading(true);
      const data = await camerasAPI.getAll();
      setCameras(data);
    } catch (error) {
      console.error("Error while fetching cameras:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadCameras();
  }, []);

  const handleAddClick = () => {
    setEditingCamera(null);
    reset({
      camera_id: "",
      name: "",
      url: "",
      model: "yolov8n.pt",
      is_active: true,
    });
    setShowModal(true);
  };

  const handleEditClick = (camera: Camera) => {
    setEditingCamera(camera);
    reset({
      camera_id: camera.camera_id,
      name: camera.name,
      url: camera.url,
      model: camera.model as "yolov8n.pt" | "yolov8s.pt" | "yolov8m.pt" | "yolov8l.pt" | "yolov8x.pt",
      is_active: camera.is_active,
    });
    setShowModal(true);
  };

  const handleDeleteClick = async (cameraId: string) => {
    if (window.confirm(`Are you sure you want to delete camera ${cameraId}?`)) {
      try {
        await camerasAPI.delete(cameraId);
        loadCameras();
      } catch (error) {
        console.error("Error while deleting camera:", error);
        alert("Failed to delete camera");
      }
    }
  };

  const handleToggleActive = async (camera: Camera) => {
    try {
      await camerasAPI.update(camera.camera_id, { is_active: !camera.is_active });
      loadCameras();
    } catch (error) {
      console.error("Error while changing camera status:", error);
      alert("Failed to change camera status");
    }
  };

  const onSubmit = async (data: CameraFormData) => {
    try {
      if (editingCamera) {
        await camerasAPI.update(editingCamera.camera_id, data);
      } else {
        await camerasAPI.create(data as Camera);
      }
      setShowModal(false);
      loadCameras();
    } catch (error) {
      console.error("Error while saving camera:", error);
      const axiosError = error as import("axios").AxiosError<{ detail: string }>;
      throw new Error(axiosError.response?.data?.detail || "An error occurred while saving");
    }
  };

  const filteredCameras = cameras.filter(camera =>
    camera.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
    camera.camera_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
    camera.url.toLowerCase().includes(searchTerm.toLowerCase())
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
            Camera management
          </h1>
          <p className="text-gray-500 dark:text-gray-400">
            Add and configure monitoring cameras in the system
          </p>
        </div>
        <Button onClick={handleAddClick} className="gap-2">
          <Plus className="h-4 w-4" />
          Add camera
        </Button>
      </div>

      <Card>
        <CardHeader>
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
            <div>
              <CardTitle className="flex items-center gap-2">
                <CameraIcon className="h-5 w-5" />
                Camera list
              </CardTitle>
              <CardDescription>
                Manage connected cameras and their configuration
              </CardDescription>
            </div>
            <div className="relative w-full md:w-64">
              <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-500 dark:text-gray-400" />
              <Input
                type="text"
                placeholder="Search cameras..."
                className="pl-9"
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
              />
            </div>
          </div>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex justify-center py-12">
              <Loader2 className="h-8 w-8 animate-spin text-blue-600 dark:text-blue-400" />
            </div>
          ) : filteredCameras.length === 0 ? (
            <div className="text-center py-12 text-gray-500 dark:text-gray-400">
              {searchTerm ? "No cameras match your search" : "No cameras configured. Add your first camera!"}
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {filteredCameras.map((camera) => (
                <Card key={camera.camera_id} className="overflow-hidden border-l-4" style={{ borderLeftColor: camera.is_active ? '#10b981' : '#ef4444' }}>
                  <CardContent className="p-6">
                    <div className="flex justify-between items-start mb-4">
                      <div>
                        <h3 className="font-bold text-lg text-gray-900 dark:text-white flex items-center gap-2">
                          {camera.name}
                        </h3>
                        <p className="text-xs text-gray-500 dark:text-gray-400 font-mono mt-1">
                          ID: {camera.camera_id}
                        </p>
                      </div>
                      <Badge variant={camera.is_active ? "success" : "destructive"} className="gap-1">
                        {camera.is_active ? <CheckCircle2 className="h-3 w-3" /> : <PowerOff className="h-3 w-3" />}
                        {camera.is_active ? "Active" : "Inactive"}
                      </Badge>
                    </div>

                    <div className="space-y-3 mb-6">
                      <div>
                        <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">URL</span>
                        <p className="text-sm text-gray-700 dark:text-gray-300 truncate bg-gray-50 dark:bg-gray-900 p-1.5 rounded border border-gray-100 dark:border-gray-800 font-mono" title={camera.url}>
                          {camera.url}
                        </p>
                      </div>
                      <div>
                        <span className="text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">Model AI</span>
                        <p className="text-sm text-gray-700 dark:text-gray-300">
                          {availableModels.find(m => m.filename === camera.model)?.name || camera.model}
                        </p>
                      </div>
                    </div>

                    <div className="flex justify-between items-center pt-4 border-t border-gray-100 dark:border-gray-800">
                      <div className="flex gap-2">
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleEditClick(camera)}
                          title="Edit"
                        >
                          <Pencil className="h-4 w-4" />
                        </Button>
                        <Button
                          variant="outline"
                          size="sm"
                          onClick={() => handleToggleActive(camera)}
                          title={camera.is_active ? "Disable" : "Enable"}
                          className={camera.is_active ? "text-orange-600 hover:text-orange-700 hover:bg-orange-50 dark:hover:bg-orange-900/20" : "text-green-600 hover:text-green-700 hover:bg-green-50 dark:hover:bg-green-900/20"}
                        >
                          {camera.is_active ? <PowerOff className="h-4 w-4" /> : <Power className="h-4 w-4" />}
                        </Button>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => handleDeleteClick(camera.camera_id)}
                        className="text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20"
                        title="Delete"
                      >
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ))}
            </div>
          )}
        </CardContent>
      </Card>

      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/50 backdrop-blur-sm">
          <Card className="w-full max-w-lg shadow-xl animate-in fade-in zoom-in duration-200">
            <CardHeader className="flex flex-row items-center justify-between">
              <CardTitle>
                {editingCamera ? "Edit camera" : "Add new camera"}
              </CardTitle>
              <Button variant="ghost" size="icon" onClick={() => setShowModal(false)}>
                <X className="h-5 w-5" />
              </Button>
            </CardHeader>
            <form onSubmit={handleSubmit(onSubmit)}>
              <CardContent className="space-y-4">
                {(errors.root || Object.keys(errors).length > 0) && (
                  <div className="bg-red-50 dark:bg-red-900/20 text-red-600 dark:text-red-400 p-3 rounded-md text-sm flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4" />
                    {errors.root?.message || "Check the entered data"}
                  </div>
                )}

                <div className="space-y-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Camera ID (unique)
                  </label>
                  <Input
                    {...register("camera_id")}
                    disabled={!!editingCamera}
                    placeholder="e.g. cam_entrance"
                  />
                  {errors.camera_id && (
                    <p className="text-sm text-destructive">{errors.camera_id.message}</p>
                  )}
                  {editingCamera && (
                    <p className="text-xs text-gray-500 dark:text-gray-400">
                      Camera ID cannot be changed after creation.
                    </p>
                  )}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Display name
                  </label>
                  <Input
                    {...register("name")}
                    placeholder="e.g. Entrance Camera"
                  />
                  {errors.name && (
                    <p className="text-sm text-destructive">{errors.name.message}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Stream URL / File path
                  </label>
                  <Input
                    {...register("url")}
                    placeholder="rtsp://... or http://... or /dev/video0"
                  />
                  {errors.url && (
                    <p className="text-sm text-destructive">{errors.url.message}</p>
                  )}
                </div>

                <div className="space-y-2">
                  <label className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    AI model
                  </label>
                  <select
                    {...register("model")}
                    className="flex h-10 w-full rounded-md border border-gray-200 bg-white px-3 py-2 text-sm ring-offset-white file:border-0 file:bg-transparent file:text-sm file:font-medium placeholder:text-gray-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-gray-950 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-800 dark:bg-gray-950 dark:ring-offset-gray-950 dark:placeholder:text-gray-400 dark:focus-visible:ring-gray-300"
                  >
                    {availableModels.map((model) => (
                      <option key={model.filename} value={model.filename}>
                        {model.name}
                      </option>
                    ))}
                  </select>
                  {errors.model && (
                    <p className="text-sm text-destructive">{errors.model.message}</p>
                  )}
                </div>

                <div className="flex items-center gap-2 pt-2">
                  <input
                    type="checkbox"
                    id="active"
                    {...register("is_active")}
                    className="h-4 w-4 rounded border-gray-300 text-blue-600 focus:ring-blue-500 dark:border-gray-600 dark:bg-gray-700"
                  />
                  <label htmlFor="active" className="text-sm font-medium text-gray-700 dark:text-gray-300">
                    Active camera
                  </label>
                </div>
              </CardContent>
              <div className="flex justify-end gap-3 p-6 pt-0">
                <Button type="button" variant="outline" onClick={() => setShowModal(false)}>
                  Cancel
                </Button>
                <Button type="submit" disabled={isSubmitting} className="gap-2">
                  {isSubmitting ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Saving...
                    </>
                  ) : (
                    <>
                      <Save className="h-4 w-4" />
                      {editingCamera ? "Save changes" : "Add camera"}
                    </>
                  )}
                </Button>
              </div>
            </form>
          </Card>
        </div>
      )}
    </div>
  );
};

export default CamerasPage;




