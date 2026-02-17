
import React, { useState, useRef, useEffect, useCallback } from "react";
import { Button } from "./ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "./ui/Card";
import { Badge } from "./ui/Badge";
import { Trash2, Save, X, Plus, Eye, EyeOff } from "lucide-react";
import type { DetectionZone } from "../services/api";

interface DetectionZoneEditorProps {
  imageUrl: string;
  zones: DetectionZone[];
  onZonesChange: (zones: DetectionZone[]) => void;
  onSave: () => void;
  onCancel: () => void;
}

const ZONE_COLORS = [
  "rgba(59, 130, 246, 0.3)",
  "rgba(34, 197, 94, 0.3)",
  "rgba(234, 179, 8, 0.3)",
  "rgba(239, 68, 68, 0.3)",
  "rgba(168, 85, 247, 0.3)",
];

const BORDER_COLORS = [
  "rgb(59, 130, 246)",
  "rgb(34, 197, 94)",
  "rgb(234, 179, 8)",
  "rgb(239, 68, 68)",
  "rgb(168, 85, 247)",
];

const DetectionZoneEditor: React.FC<DetectionZoneEditorProps> = ({
  imageUrl,
  zones,
  onZonesChange,
  onSave,
  onCancel,
}) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const [currentPolygon, setCurrentPolygon] = useState<Array<{ x: number; y: number }>>([]);
  const [isDrawing, setIsDrawing] = useState(false);
  const [showZones, setShowZones] = useState(true);
  const [hoveredZoneIndex, setHoveredZoneIndex] = useState<number | null>(null);

  const [isDragging, setIsDragging] = useState(false);
  const [draggedPoint, setDraggedPoint] = useState<{ zoneIndex: number; pointIndex: number } | null>(null);

  const drawCanvas = useCallback(() => {
    const canvas = canvasRef.current;
    const image = imageRef.current;
    if (!canvas || !image) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.drawImage(image, 0, 0, canvas.width, canvas.height);

    if (!showZones) return;

    zones.forEach((zone, index) => {
      if (zone.points.length < 2) return;

      const fillColor = ZONE_COLORS[index % ZONE_COLORS.length];
      const strokeColor = BORDER_COLORS[index % BORDER_COLORS.length];
      const isHovered = hoveredZoneIndex === index;

      ctx.beginPath();
      zone.points.forEach((point, i) => {
        const x = point.x * canvas.width;
        const y = point.y * canvas.height;
        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
      });
      ctx.closePath();

      ctx.fillStyle = isHovered ? fillColor.replace("0.3", "0.5") : fillColor;
      ctx.fill();

      ctx.strokeStyle = strokeColor;
      ctx.lineWidth = isHovered ? 3 : 2;
      ctx.stroke();

      zone.points.forEach((point, pointIdx) => {
        const x = point.x * canvas.width;
        const y = point.y * canvas.height;
        const isBeingDragged = draggedPoint?.zoneIndex === index && draggedPoint?.pointIndex === pointIdx;
        const pointRadius = isBeingDragged ? 8 : (isHovered ? 6 : 5);

        ctx.beginPath();
        ctx.arc(x, y, pointRadius, 0, 2 * Math.PI);
        ctx.fillStyle = isBeingDragged ? "rgb(34, 197, 94)" : strokeColor;
        ctx.fill();
        ctx.strokeStyle = "white";
        ctx.lineWidth = 2;
        ctx.stroke();

        if (isBeingDragged || isHovered) {
          ctx.beginPath();
          ctx.arc(x, y, pointRadius + 3, 0, 2 * Math.PI);
          ctx.strokeStyle = isBeingDragged ? "rgb(34, 197, 94)" : strokeColor;
          ctx.lineWidth = 1;
          ctx.stroke();
        }
      });

      if (zone.points.length > 0) {
        const firstPoint = zone.points[0];
        const x = firstPoint.x * canvas.width;
        const y = firstPoint.y * canvas.height;
        ctx.fillStyle = strokeColor;
        ctx.font = "bold 14px sans-serif";
        ctx.fillText(`Zone ${index + 1}`, x + 10, y - 10);
      }
    });

    if (currentPolygon.length > 0) {
      ctx.beginPath();
      currentPolygon.forEach((point, i) => {
        const x = point.x * canvas.width;
        const y = point.y * canvas.height;
        if (i === 0) {
          ctx.moveTo(x, y);
        } else {
          ctx.lineTo(x, y);
        }
      });

      ctx.strokeStyle = "rgba(59, 130, 246, 0.8)";
      ctx.lineWidth = 2;
      ctx.setLineDash([5, 5]);
      ctx.stroke();
      ctx.setLineDash([]);

      currentPolygon.forEach((point, i) => {
        const x = point.x * canvas.width;
        const y = point.y * canvas.height;
        ctx.beginPath();
        ctx.arc(x, y, 5, 0, 2 * Math.PI);
        ctx.fillStyle = i === 0 ? "rgb(34, 197, 94)" : "rgb(59, 130, 246)";
        ctx.fill();
        ctx.strokeStyle = "white";
        ctx.lineWidth = 2;
        ctx.stroke();
      });
    }
  }, [currentPolygon, draggedPoint, hoveredZoneIndex, showZones, zones]);

  useEffect(() => {
    drawCanvas();
  }, [drawCanvas, imageUrl]);

  const handleCanvasClick = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (isDragging) return;
    if (!isDrawing) return;

    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();

    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;

    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;

    const x = (clickX * scaleX) / canvas.width;
    const y = (clickY * scaleY) / canvas.height;

    setCurrentPolygon([...currentPolygon, { x, y }]);
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (isDrawing) return;

    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;
    const x = (clickX * scaleX) / canvas.width;
    const y = (clickY * scaleY) / canvas.height;

    const clickRadius = 10 / canvas.width;

    for (let zoneIndex = 0; zoneIndex < zones.length; zoneIndex++) {
      const zone = zones[zoneIndex];
      for (let pointIndex = 0; pointIndex < zone.points.length; pointIndex++) {
        const point = zone.points[pointIndex];
        const distance = Math.sqrt(
          Math.pow(point.x - x, 2) + Math.pow(point.y - y, 2)
        );

        if (distance < clickRadius) {
          setIsDragging(true);
          setDraggedPoint({ zoneIndex, pointIndex });
          return;
        }
      }
    }
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (!isDragging || !draggedPoint) return;

    const canvas = canvasRef.current;
    if (!canvas) return;

    const rect = canvas.getBoundingClientRect();
    const scaleX = canvas.width / rect.width;
    const scaleY = canvas.height / rect.height;
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;
    const x = Math.max(0, Math.min(1, (clickX * scaleX) / canvas.width));
    const y = Math.max(0, Math.min(1, (clickY * scaleY) / canvas.height));

    const newZones = zones.map((zone, zoneIdx) => {
      if (zoneIdx === draggedPoint.zoneIndex) {
        return {
          ...zone,
          points: zone.points.map((point, pointIdx) => {
            if (pointIdx === draggedPoint.pointIndex) {
              return { x, y };
            }
            return point;
          })
        };
      }
      return zone;
    });

    onZonesChange(newZones);
  };

  const handleMouseUp = () => {
    setIsDragging(false);
    setDraggedPoint(null);
  };

  const handleCanvasDoubleClick = () => {
    if (currentPolygon.length >= 3) {
      completePolygon();
    }
  };

  const completePolygon = useCallback(() => {
    if (currentPolygon.length >= 3) {
      onZonesChange([...zones, { points: currentPolygon }]);
      setCurrentPolygon([]);
      setIsDrawing(false);
    }
  }, [currentPolygon, onZonesChange, zones]);

  const cancelCurrentPolygon = useCallback(() => {
    setCurrentPolygon([]);
    setIsDrawing(false);
  }, []);

  const deleteZone = (index: number) => {
    const newZones = zones.filter((_, i) => i !== index);
    onZonesChange(newZones);
  };

  const clearAllZones = () => {
    onZonesChange([]);
    setCurrentPolygon([]);
    setIsDrawing(false);
  };

  const handleImageLoad = () => {
    const canvas = canvasRef.current;
    const image = imageRef.current;
    if (canvas && image) {
      canvas.width = image.naturalWidth;
      canvas.height = image.naturalHeight;
      drawCanvas();
    }
  };

  useEffect(() => {
    const handleKeyPress = (e: KeyboardEvent) => {
      if (e.key === "Enter") {
        completePolygon();
      } else if (e.key === "Escape") {
        cancelCurrentPolygon();
      }
    };

    window.addEventListener("keydown", handleKeyPress);
    return () => window.removeEventListener("keydown", handleKeyPress);
  }, [cancelCurrentPolygon, completePolygon]);

  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center justify-between">
            <span>Define detection zones</span>
            <div className="flex gap-2">
              <Button
                variant="outline"
                size="sm"
                onClick={() => setShowZones(!showZones)}
                className="gap-2"
              >
                {showZones ? <Eye className="h-4 w-4" /> : <EyeOff className="h-4 w-4" />}
                {showZones ? "Hide zones" : "Show zones"}
              </Button>
              <Button
                variant="outline"
                size="sm"
                onClick={onCancel}
                className="gap-2"
              >
                <X className="h-4 w-4" />
                Cancel
              </Button>
            </div>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="relative border-2 border-dashed border-gray-300 dark:border-gray-700 rounded-lg overflow-hidden bg-gray-50 dark:bg-gray-900">
              <img
                ref={imageRef}
                src={imageUrl}
                alt="Camera preview"
                className="hidden"
                onLoad={handleImageLoad}
                crossOrigin="anonymous"
              />
              <canvas
                ref={canvasRef}
                onClick={handleCanvasClick}
                onMouseDown={handleMouseDown}
                onMouseMove={handleMouseMove}
                onMouseUp={handleMouseUp}
                onMouseLeave={handleMouseUp}
                onDoubleClick={handleCanvasDoubleClick}
                className="w-full h-auto cursor-crosshair"
                style={{
                  maxHeight: "600px",
                  cursor: isDragging ? "grabbing" : isDrawing ? "crosshair" : "grab"
                }}
              />
              {isDrawing && (
                <div className="absolute top-2 left-2 bg-blue-600 text-white px-3 py-1 rounded-md text-sm font-medium">
                  Click to add points • Double-click or press Enter to finish • Escape to cancel
                </div>
              )}
              {!isDrawing && zones.length > 0 && (
                <div className="absolute top-2 left-2 bg-green-600 text-white px-3 py-1 rounded-md text-sm font-medium">
                  Drag points to adjust zones
                </div>
              )}
            </div>

            <div className="flex flex-wrap gap-2">
              <Button
                onClick={() => setIsDrawing(true)}
                disabled={isDrawing}
                className="gap-2"
              >
                <Plus className="h-4 w-4" />
                {isDrawing ? "Drawing..." : "Draw new zone"}
              </Button>

              {isDrawing && currentPolygon.length >= 3 && (
                <Button
                  onClick={completePolygon}
                  variant="default"
                  className="gap-2 bg-green-600 hover:bg-green-700"
                >
                  Complete polygon ({currentPolygon.length} points)
                </Button>
              )}

              {isDrawing && (
                <Button
                  onClick={cancelCurrentPolygon}
                  variant="outline"
                  className="gap-2"
                >
                  <X className="h-4 w-4" />
                  Cancel drawing
                </Button>
              )}

              {zones.length > 0 && (
                <>
                  <Button
                    onClick={clearAllZones}
                    variant="outline"
                    className="gap-2 text-red-600 hover:text-red-700"
                  >
                    <Trash2 className="h-4 w-4" />
                    Clear all zones
                  </Button>
                  <Button
                    onClick={onSave}
                    className="gap-2 bg-green-600 hover:bg-green-700 ml-auto"
                  >
                    <Save className="h-4 w-4" />
                    Save zones ({zones.length})
                  </Button>
                </>
              )}
            </div>

            {zones.length > 0 && (
              <div className="space-y-2">
                <h3 className="text-sm font-medium text-gray-700 dark:text-gray-300">
                  Defined zones ({zones.length})
                </h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-2">
                  {zones.map((zone, index) => (
                    <div
                      key={index}
                      className="flex items-center justify-between p-2 bg-gray-50 dark:bg-gray-900 rounded border border-gray-200 dark:border-gray-800 hover:border-blue-500 dark:hover:border-blue-400 transition-colors cursor-pointer"
                      onMouseEnter={() => setHoveredZoneIndex(index)}
                      onMouseLeave={() => setHoveredZoneIndex(null)}
                    >
                      <div className="flex items-center gap-2">
                        <div
                          className="w-4 h-4 rounded"
                          style={{ backgroundColor: BORDER_COLORS[index % BORDER_COLORS.length] }}
                        />
                        <span className="text-sm font-medium">Zone {index + 1}</span>
                        <Badge variant="outline" className="text-xs">
                          {zone.points.length} pts
                        </Badge>
                      </div>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => deleteZone(index)}
                        className="h-6 w-6 p-0 text-red-600 hover:text-red-700 hover:bg-red-50 dark:hover:bg-red-900/20"
                      >
                        <Trash2 className="h-3 w-3" />
                      </Button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </CardContent>
      </Card>
    </div>
  );
};

export default DetectionZoneEditor;



