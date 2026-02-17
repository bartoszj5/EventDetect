import React, { useState, useEffect, useCallback } from "react";
import type { Event } from "../services/api";
import { eventsAPI } from "../services/api";
import websocketService from "../services/websocket";
import type { EventUpdate } from "../services/websocket";
import DetectionImageComponent from "./DetectionImageComponent";
import { getCategoryForClass, getCategoryDisplayName } from "../data/objectCategories";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import { Loader2, AlertTriangle, Inbox, Bell, X, RefreshCw, User, Car, Dog, Cat, Box, Info, Maximize2 } from "lucide-react";

interface EventListComponentProps {
  limit?: number;
}

const EventListComponent: React.FC<EventListComponentProps> = ({
  limit = 20
}) => {
  const [events, setEvents] = useState<Event[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [modalImage, setModalImage] = useState<{
    src: string;
    title: string;
    detectedObjects?: Array<{
      class_name: string;
      confidence: number;
      bbox: [number, number, number, number];
    }>;
  } | null>(null);
  const [newEventNotification, setNewEventNotification] = useState<{
    show: boolean;
    event: Event | null;
  }>({ show: false, event: null });

  const showNewEventNotification = useCallback((event: Event) => {
    setNewEventNotification({ show: true, event });

    setTimeout(() => {
      setNewEventNotification({ show: false, event: null });
    }, 5000);
  }, []);

  const fetchEvents = useCallback(async () => {
    try {
      setError(null);
      const data = await eventsAPI.getRecent(limit);
      setEvents(data);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error while fetching events"
      );
    } finally {
      setLoading(false);
    }
  }, [limit]);

  useEffect(() => {
    fetchEvents();

    const unsubscribeEventUpdate = websocketService.onEventUpdate((eventUpdate: EventUpdate) => {
      const newEvent: Event = {
        id: eventUpdate.id,
        timestamp: eventUpdate.timestamp,
        object_class: eventUpdate.object_class,
        camera_id: eventUpdate.camera_id,
        details: eventUpdate.details
      };

      setEvents(prevEvents => {
        const exists = prevEvents.some(event => event.id === newEvent.id);
        if (exists) return prevEvents;

        const updatedEvents = [newEvent, ...prevEvents];
        return updatedEvents.slice(0, limit);
      });

      showNewEventNotification(newEvent);
    });

    return () => {
      unsubscribeEventUpdate();
    };
  }, [fetchEvents, limit, showNewEventNotification]);

  useEffect(() => {
    const handleEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape" && modalImage) {
        setModalImage(null);
      }
    };

    if (modalImage) {
      document.addEventListener("keydown", handleEscape);
      document.body.style.overflow = "hidden";
    }

    return () => {
      document.removeEventListener("keydown", handleEscape);
      document.body.style.overflow = "unset";
    };
  }, [modalImage]);

  const formatTimestamp = (timestamp: string) => {
    return new Date(timestamp).toLocaleString("en-US");
  };

  const getObjectClassIcon = (objectClass: string) => {
    switch (objectClass.toLowerCase()) {
      case "person":
        return <User className="h-5 w-5" />;
      case "car":
        return <Car className="h-5 w-5" />;
      case "dog":
        return <Dog className="h-5 w-5" />;
      case "cat":
        return <Cat className="h-5 w-5" />;
      default:
        return <Box className="h-5 w-5" />;
    }
  };

  const getConfidenceBadgeVariant = (confidence?: number) => {
    if (!confidence) return "secondary";
    if (confidence >= 0.8) return "success";
    if (confidence >= 0.6) return "warning";
    return "destructive";
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center p-8">
        <Loader2 className="h-8 w-8 animate-spin text-blue-600 dark:text-blue-400 mr-2" />
        <span className="text-gray-600 dark:text-gray-300">Loading events...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-lg p-4">
        <div className="flex items-center">
          <AlertTriangle className="h-5 w-5 text-red-600 dark:text-red-400 mr-2" />
          <div>
            <h3 className="text-red-800 dark:text-red-200 font-medium">Error</h3>
            <p className="text-red-600 dark:text-red-300 text-sm">{error}</p>
          </div>
        </div>
        <Button
          variant="destructive"
          size="sm"
          onClick={fetchEvents}
          className="mt-3"
        >
          Try again
        </Button>
      </div>
    );
  }

  if (events.length === 0) {
    return (
      <div className="text-center p-8 bg-gray-50 dark:bg-gray-800/50 rounded-lg border border-dashed border-gray-200 dark:border-gray-700">
        <Inbox className="h-10 w-10 mx-auto text-gray-400 mb-4" />
        <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">No events</h3>
        <p className="text-gray-600 dark:text-gray-400">No events have been detected yet.</p>
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {newEventNotification.show && newEventNotification.event && (
        <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4 animate-fade-in">
          <div className="flex items-center justify-between">
            <div className="flex items-center">
              <Bell className="h-5 w-5 text-green-600 dark:text-green-400 mr-2" />
              <div>
                <h3 className="text-green-800 dark:text-green-200 font-medium">
                  New event detected!
                </h3>
                <p className="text-green-600 dark:text-green-300 text-sm flex items-center gap-1">
                  {getObjectClassIcon(newEventNotification.event.object_class)}
                  {newEventNotification.event.object_class} on camera {newEventNotification.event.camera_id}
                </p>
              </div>
            </div>
            <Button
              variant="ghost"
              size="icon"
              onClick={() => setNewEventNotification({ show: false, event: null })}
              className="text-green-600 dark:text-green-400 hover:text-green-800 dark:hover:text-green-200 hover:bg-green-100 dark:hover:bg-green-900/40"
            >
              <X className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}

      <div className="flex justify-between items-center">
        <h2 className="text-xl font-semibold text-gray-900 dark:text-white">
          Latest events ({events.length})
        </h2>
        <Button
          variant="outline"
          size="sm"
          onClick={fetchEvents}
          className="gap-2"
        >
          <RefreshCw className="h-3 w-3" />
          Refresh
        </Button>
      </div>

      <div className="bg-white dark:bg-gray-800 shadow rounded-lg overflow-hidden border border-gray-200 dark:border-gray-700">
        <div className="divide-y divide-gray-200 dark:divide-gray-700">
          {events.map((event) => (
            <div key={event.id} className="p-4 hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
              <div className="flex items-start gap-4 flex-1">
                <div className="p-3 bg-blue-50 dark:bg-blue-900/20 rounded-full text-blue-600 dark:text-blue-400 shrink-0">
                  {getObjectClassIcon(event.object_class)}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2 mb-1">
                    <h3 className="text-sm font-medium text-gray-900 dark:text-white truncate">
                      {event.object_class}
                    </h3>
                    <Badge variant="outline" className="text-xs font-normal">
                      {event.camera_id}
                    </Badge>
                  </div>
                  <p className="text-xs text-gray-500 dark:text-gray-400 mb-1">
                    {getCategoryDisplayName(getCategoryForClass(event.object_class))} • {formatTimestamp(event.timestamp)}
                  </p>
                  {event.details?.rule_name && (
                    <div className="flex items-center gap-1 text-xs text-gray-500 dark:text-gray-400">
                      <Info className="h-3 w-3" />
                      Rule: {event.details.rule_name}
                    </div>
                  )}
                </div>
              </div>

              <div className="flex items-center gap-4 w-full sm:w-auto justify-between sm:justify-end">
                {event.details?.confidence && (
                  <Badge variant={getConfidenceBadgeVariant(event.details.confidence)}>
                    {(event.details.confidence * 100).toFixed(1)}%
                  </Badge>
                )}

                {event.details?.frame ? (
                  <div
                    className="group relative cursor-pointer shrink-0"
                    onClick={() => {
                      setModalImage({
                        src: `data:image/jpeg;base64,${event.details?.frame}`,
                        title: `Camera snapshot - ${event.object_class} #${event.id}`,
                        detectedObjects: event.details?.bbox && event.details?.confidence ? [{
                          class_name: event.object_class,
                          confidence: event.details.confidence,
                          bbox: event.details.bbox
                        }] : []
                      });
                    }}
                  >
                    <DetectionImageComponent
                      src={`data:image/jpeg;base64,${event.details.frame}`}
                      alt="Camera snapshot"
                      detectedObjects={event.details?.bbox && event.details?.confidence ? [{
                        class_name: event.object_class,
                        confidence: event.details.confidence,
                        bbox: event.details.bbox
                      }] : []}
                      className="w-24 h-16 object-cover rounded-md border border-gray-200 dark:border-gray-700 shadow-sm hover:opacity-90 transition-opacity"
                      showBoundingBoxes={false}
                    />
                    <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity bg-black/30 rounded-md">
                      <Maximize2 className="h-5 w-5 text-white drop-shadow-md" />
                    </div>
                  </div>
                ) : (
                  <div className="w-24 h-16 bg-gray-100 dark:bg-gray-800 rounded-md border border-gray-200 dark:border-gray-700 flex items-center justify-center shrink-0">
                    <span className="text-gray-400 dark:text-gray-500 text-xs italic">None</span>
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
      {modalImage && (
        <div
          className="fixed inset-0 bg-black/80 backdrop-blur-sm flex items-center justify-center z-50 p-4"
          onClick={() => setModalImage(null)}
        >
          <div className="relative max-w-5xl w-full max-h-[90vh] flex flex-col bg-white dark:bg-gray-900 rounded-lg shadow-2xl overflow-hidden" onClick={e => e.stopPropagation()}>
            <div className="flex items-center justify-between p-4 border-b border-gray-200 dark:border-gray-800">
              <h3 className="text-lg font-medium text-gray-900 dark:text-white">{modalImage.title}</h3>
              <Button variant="ghost" size="icon" onClick={() => setModalImage(null)}>
                <X className="h-5 w-5" />
              </Button>
            </div>
            <div className="flex-1 overflow-auto p-4 bg-gray-100 dark:bg-gray-950 flex items-center justify-center">
              <DetectionImageComponent
                src={modalImage.src}
                alt={modalImage.title}
                detectedObjects={modalImage.detectedObjects || []}
                className="max-w-full max-h-full object-contain rounded shadow-lg"
                showBoundingBoxes={false}
              />
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default EventListComponent;


