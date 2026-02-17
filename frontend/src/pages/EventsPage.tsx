
import React, { useState, useEffect, useMemo, useCallback, useRef } from "react";
import type { Event } from "../services/api";
import { eventsAPI } from "../services/api";
import websocketService from "../services/websocket";
import type { EventUpdate } from "../services/websocket";
import DetectionImageComponent from "../components/DetectionImageComponent";
import { Card, CardContent, CardHeader, CardTitle } from "../components/ui/Card";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import {
  Search,
  Filter,
  Calendar,
  RefreshCw,
  AlertTriangle,
  Inbox,
  ChevronLeft,
  ChevronRight,
  User,
  Car,
  Truck,
  Bike,
  Bus,
  Cat,
  Dog,
  Bird,
  Box,
  Info,
  Maximize2,
  X
} from "lucide-react";

const EVENTS_BATCH_SIZE = 100;

const EventsPage: React.FC = () => {
  const [events, setEvents] = useState<Event[]>([]);
  const [totalEventsCount, setTotalEventsCount] = useState(0);
  const eventIdsRef = useRef<Set<number>>(new Set());
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [eventsPerPage] = useState(20);
  const [searchTerm, setSearchTerm] = useState("");
  const [filterCamera, setFilterCamera] = useState("");
  const [filterObjectClass, setFilterObjectClass] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [debouncedSearchTerm, setDebouncedSearchTerm] = useState(searchTerm);
  const [hasMore, setHasMore] = useState(true);

  const [modalImage, setModalImage] = useState<{
    src: string;
    title: string;
    detectedObjects?: Array<{
      class_name: string;
      confidence: number;
      bbox: [number, number, number, number];
    }>;
  } | null>(null);

  const [uniqueCameras, setUniqueCameras] = useState<string[]>([]);
  const [uniqueObjectClasses, setUniqueObjectClasses] = useState<string[]>([]);

  useEffect(() => {
    const timerId = setTimeout(() => {
      setDebouncedSearchTerm(searchTerm);
    }, 500);

    return () => {
      clearTimeout(timerId);
    };
  }, [searchTerm]);

  const refreshEvents = async () => {
    try {
      setError(null);

      const [allEvents, totalCount] = await Promise.all([
        eventsAPI.getRecent(EVENTS_BATCH_SIZE),
        eventsAPI.getCount(),
      ]);
      setEvents(allEvents);
      setTotalEventsCount(totalCount);
      eventIdsRef.current = new Set(allEvents.map((event) => event.id));

      setHasMore(allEvents.length === EVENTS_BATCH_SIZE);

      const cameras = [...new Set(allEvents.map((e) => e.camera_id))];
      const objectClasses = [...new Set(allEvents.map((e) => e.object_class))];
      setUniqueCameras(cameras);
      setUniqueObjectClasses(objectClasses);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error while refreshing events"
      );
    }
  };

  const loadMoreEvents = useCallback(async () => {
    if (loadingMore || !hasMore) return;

    try {
      setLoadingMore(true);
      setError(null);

      const currentCount = events.length;
      const moreEvents = await eventsAPI.getRecent(EVENTS_BATCH_SIZE, currentCount);

      if (moreEvents.length === 0) {
        setHasMore(false);
        return;
      }

      setEvents(prevEvents => {
        const existingIds = new Set(prevEvents.map(e => e.id));
        const newEvents = moreEvents.filter(e => !existingIds.has(e.id));
        newEvents.forEach((event) => eventIdsRef.current.add(event.id));
        const combined = [...prevEvents, ...newEvents];

        setHasMore(moreEvents.length === EVENTS_BATCH_SIZE);

        return combined;
      });

      setUniqueCameras(prevCameras => {
        const newCameras = [...new Set(moreEvents.map((e) => e.camera_id))];
        return [...new Set([...prevCameras, ...newCameras])];
      });

      setUniqueObjectClasses(prevClasses => {
        const newClasses = [...new Set(moreEvents.map((e) => e.object_class))];
        return [...new Set([...prevClasses, ...newClasses])];
      });

    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Error while loading more events"
      );
    } finally {
      setLoadingMore(false);
    }
  }, [loadingMore, hasMore, events.length]);

  useEffect(() => {
    const loadInitialEvents = async () => {
      try {
        setError(null);
        setLoading(true);

        const [allEvents, totalCount] = await Promise.all([
          eventsAPI.getRecent(EVENTS_BATCH_SIZE),
          eventsAPI.getCount(),
        ]);
        setEvents(allEvents);
        setTotalEventsCount(totalCount);
        eventIdsRef.current = new Set(allEvents.map((event) => event.id));

        setHasMore(allEvents.length === EVENTS_BATCH_SIZE);

        const cameras = [...new Set(allEvents.map((e) => e.camera_id))];
        const objectClasses = [...new Set(allEvents.map((e) => e.object_class))];
        setUniqueCameras(cameras);
        setUniqueObjectClasses(objectClasses);
      } catch (err) {
        setError(
          err instanceof Error ? err.message : "Error while fetching events"
        );
      } finally {
        setLoading(false);
      }
    };

    loadInitialEvents();

    const unsubscribeEventUpdate = websocketService.onEventUpdate((eventUpdate: EventUpdate) => {
      const newEvent: Event = {
        id: eventUpdate.id,
        timestamp: eventUpdate.timestamp,
        object_class: eventUpdate.object_class,
        camera_id: eventUpdate.camera_id,
        details: eventUpdate.details
      };

      if (eventIdsRef.current.has(newEvent.id)) {
        return;
      }
      eventIdsRef.current.add(newEvent.id);

      setEvents(prevEvents => [newEvent, ...prevEvents]);
      setTotalEventsCount((prevCount) => prevCount + 1);

      setUniqueCameras(prevCameras => {
        if (!prevCameras.includes(eventUpdate.camera_id)) {
          return [...prevCameras, eventUpdate.camera_id];
        }
        return prevCameras;
      });

      setUniqueObjectClasses(prevObjectClasses => {
        if (!prevObjectClasses.includes(eventUpdate.object_class)) {
          return [...prevObjectClasses, eventUpdate.object_class];
        }
        return prevObjectClasses;
      });
    });

    return () => {
      unsubscribeEventUpdate();
    };
  }, []);

  const { filteredAndPaginatedEvents, totalFilteredEvents } = useMemo(() => {
    let filtered = [...events];

    if (debouncedSearchTerm) {
      filtered = filtered.filter(
        (event) =>
          event.object_class
            .toLowerCase()
            .includes(debouncedSearchTerm.toLowerCase()) ||
          event.camera_id
            .toLowerCase()
            .includes(debouncedSearchTerm.toLowerCase())
      );
    }

    if (filterCamera) {
      filtered = filtered.filter(
        (event) => event.camera_id === filterCamera
      );
    }

    if (filterObjectClass) {
      filtered = filtered.filter(
        (event) => event.object_class === filterObjectClass
      );
    }

    if (dateFrom) {
      const fromDate = new Date(dateFrom);
      filtered = filtered.filter(
        (event) => new Date(event.timestamp) >= fromDate
      );
    }

    if (dateTo) {
      const toDate = new Date(dateTo);
      toDate.setHours(23, 59, 59, 999);
      filtered = filtered.filter(
        (event) => new Date(event.timestamp) <= toDate
      );
    }

    const totalFiltered = filtered.length;

    const startIndex = (currentPage - 1) * eventsPerPage;
    const endIndex = startIndex + eventsPerPage;
    const paginated = filtered.slice(startIndex, endIndex);

    return {
      filteredAndPaginatedEvents: paginated,
      totalFilteredEvents: totalFiltered
    };
  }, [
    events,
    currentPage,
    debouncedSearchTerm,
    filterCamera,
    filterObjectClass,
    dateFrom,
    dateTo,
    eventsPerPage,
  ]);

  useEffect(() => {
    setCurrentPage(1);
  }, [debouncedSearchTerm, filterCamera, filterObjectClass, dateFrom, dateTo]);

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

  const clearFilters = useCallback(() => {
    setSearchTerm("");
    setFilterCamera("");
    setFilterObjectClass("");
    setDateFrom("");
    setDateTo("");
    setCurrentPage(1);
  }, []);

  const formatTimestamp = useCallback((timestamp: string) => {
    return new Date(timestamp).toLocaleString("en-US", {
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  }, []);

  const getObjectClassIcon = useCallback((objectClass: string) => {
    switch (objectClass.toLowerCase()) {
      case "person": return <User className="h-5 w-5" />;
      case "car": return <Car className="h-5 w-5" />;
      case "truck": return <Truck className="h-5 w-5" />;
      case "bicycle": return <Bike className="h-5 w-5" />;
      case "motorcycle": return <Bike className="h-5 w-5" />;
      case "bus": return <Bus className="h-5 w-5" />;
      case "cat": return <Cat className="h-5 w-5" />;
      case "dog": return <Dog className="h-5 w-5" />;
      case "bird": return <Bird className="h-5 w-5" />;
      default: return <Box className="h-5 w-5" />;
    }
  }, []);

  const getConfidenceBadgeVariant = useCallback((confidence?: number) => {
    if (!confidence) return "secondary";
    if (confidence >= 0.8) return "success";
    if (confidence >= 0.6) return "warning";
    return "destructive";
  }, []);

  const totalPages = Math.ceil(totalFilteredEvents / eventsPerPage);

  const renderPagination = () => {
    if (totalPages <= 1) return null;

    const pages = [];
    const maxVisiblePages = 5;
    let startPage = Math.max(1, currentPage - Math.floor(maxVisiblePages / 2));
    const endPage = Math.min(totalPages, startPage + maxVisiblePages - 1);

    if (endPage - startPage + 1 < maxVisiblePages) {
      startPage = Math.max(1, endPage - maxVisiblePages + 1);
    }

    if (currentPage > 1) {
      pages.push(
        <Button
          key="prev"
          variant="outline"
          size="sm"
          onClick={() => setCurrentPage(currentPage - 1)}
          className="rounded-r-none"
        >
          <ChevronLeft className="h-4 w-4 mr-1" />
          Previous
        </Button>
      );
    }

    for (let i = startPage; i <= endPage; i++) {
      pages.push(
        <Button
          key={i}
          variant={currentPage === i ? "default" : "outline"}
          size="sm"
          onClick={() => setCurrentPage(i)}
          className={`rounded-none ${currentPage === i ? "z-10" : ""}`}
        >
          {i}
        </Button>
      );
    }

    if (currentPage < totalPages) {
      pages.push(
        <Button
          key="next"
          variant="outline"
          size="sm"
          onClick={() => setCurrentPage(currentPage + 1)}
          className="rounded-l-none"
        >
          Next
          <ChevronRight className="h-4 w-4 ml-1" />
        </Button>
      );
    }

    return (
      <div className="flex justify-center items-center mt-6">
        <div className="flex rounded-md shadow-sm">
          {pages}
        </div>
      </div>
    );
  };

  if (loading) {
    return (
      <div className="flex justify-center items-center p-12">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 dark:border-blue-400"></div>
        <span className="ml-3 text-gray-600 dark:text-gray-300">Loading events...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-3xl font-bold tracking-tight text-gray-900 dark:text-white">
            Browse Events
          </h1>
          <p className="text-gray-500 dark:text-gray-400">
            All detected events with filtering and search
          </p>
        </div>
        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-sm text-gray-500 dark:text-gray-400">Total events</div>
            <div className="text-2xl font-bold text-blue-600 dark:text-blue-400">
              {totalEventsCount}
            </div>
          </div>
        </div>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-lg">
            <Filter className="h-5 w-5" />
            Filters and search
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Search
              </label>
              <div className="relative">
                <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-500 dark:text-gray-400" />
                <Input
                  type="text"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="Type object class or camera..."
                  className="pl-9"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Camera
              </label>
              <select
                value={filterCamera}
                onChange={(e) => setFilterCamera(e.target.value)}
                className="flex h-10 w-full items-center justify-between rounded-md border border-gray-200 bg-white px-3 py-2 text-sm ring-offset-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-gray-950 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-800 dark:bg-gray-950 dark:ring-offset-gray-950 dark:placeholder:text-gray-400 dark:focus:ring-gray-300"
              >
                <option value="">All cameras</option>
                {uniqueCameras.map((camera) => (
                  <option key={camera} value={camera}>
                    {camera}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Object type
              </label>
              <select
                value={filterObjectClass}
                onChange={(e) => setFilterObjectClass(e.target.value)}
                className="flex h-10 w-full items-center justify-between rounded-md border border-gray-200 bg-white px-3 py-2 text-sm ring-offset-white placeholder:text-gray-500 focus:outline-none focus:ring-2 focus:ring-gray-950 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50 dark:border-gray-800 dark:bg-gray-950 dark:ring-offset-gray-950 dark:placeholder:text-gray-400 dark:focus:ring-gray-300"
              >
                <option value="">All types</option>
                {uniqueObjectClasses.map((objectClass) => (
                  <option key={objectClass} value={objectClass}>
                    {objectClass}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Date from
              </label>
              <div className="relative">
                <Calendar className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-500 dark:text-gray-400" />
                <Input
                  type="date"
                  value={dateFrom}
                  onChange={(e) => setDateFrom(e.target.value)}
                  className="pl-9"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 dark:text-gray-300 mb-1">
                Date to
              </label>
              <div className="relative">
                <Calendar className="absolute left-2.5 top-2.5 h-4 w-4 text-gray-500 dark:text-gray-400" />
                <Input
                  type="date"
                  value={dateTo}
                  onChange={(e) => setDateTo(e.target.value)}
                  className="pl-9"
                />
              </div>
            </div>

            <div className="flex items-end space-x-2">
              <Button
                variant="outline"
                onClick={clearFilters}
                className="flex-1"
              >
                Clear
              </Button>
              <Button
                onClick={refreshEvents}
                className="flex-1 gap-2"
              >
                <RefreshCw className="h-4 w-4" />
                Refresh
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>

      {error && (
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
            onClick={refreshEvents}
            className="mt-3"
          >
            Try again
          </Button>
        </div>
      )}

      {!error && (
        <Card>
          <CardContent className="p-0">
            <div className="px-6 py-4 border-b border-gray-200 dark:border-gray-700 flex justify-between items-center bg-gray-50 dark:bg-gray-900/50">
              <h2 className="text-lg font-semibold text-gray-900 dark:text-white">
                Events ({totalFilteredEvents})
              </h2>
              <div className="text-sm text-gray-500 dark:text-gray-400">
                Page {currentPage} of {totalPages}
              </div>
            </div>

            {filteredAndPaginatedEvents.length === 0 ? (
              <div className="text-center p-12">
                <Inbox className="h-12 w-12 mx-auto text-gray-400 mb-4" />
                <h3 className="text-lg font-medium text-gray-900 dark:text-white mb-2">
                  No events
                </h3>
                <p className="text-gray-600 dark:text-gray-400">
                  {searchTerm ||
                  filterCamera ||
                  filterObjectClass ||
                  dateFrom ||
                  dateTo
                    ? "No events match the search criteria."
                    : "No events have been detected yet."}
                </p>
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="min-w-full divide-y divide-gray-200 dark:divide-gray-700">
                  <thead className="bg-gray-50 dark:bg-gray-900/50">
                    <tr>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        ID
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Object
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Camera
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Time
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Confidence
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Details
                      </th>
                      <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 dark:text-gray-400 uppercase tracking-wider">
                        Image
                      </th>
                    </tr>
                  </thead>
                  <tbody className="bg-white dark:bg-gray-800 divide-y divide-gray-200 dark:divide-gray-700">
                    {filteredAndPaginatedEvents.map((event) => (
                      <tr key={event.id} className="hover:bg-gray-50 dark:hover:bg-gray-700/50 transition-colors">
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className="text-sm font-mono text-gray-500 dark:text-gray-400">
                            #{event.id}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <div className="flex items-center">
                            <div className="mr-3 p-2 bg-blue-50 dark:bg-blue-900/20 rounded-full text-blue-600 dark:text-blue-400">
                              {getObjectClassIcon(event.object_class)}
                            </div>
                            <span className="text-sm font-medium text-gray-900 dark:text-white">
                              {event.object_class}
                            </span>
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <Badge variant="outline" className="font-mono">
                            {event.camera_id}
                          </Badge>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          <span className="text-sm text-gray-900 dark:text-gray-300">
                            {formatTimestamp(event.timestamp)}
                          </span>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {event.details?.confidence && (
                            <Badge variant={getConfidenceBadgeVariant(event.details.confidence)}>
                              {(event.details.confidence * 100).toFixed(1)}%
                            </Badge>
                          )}
                        </td>
                        <td className="px-6 py-4">
                          <div className="text-sm text-gray-900 dark:text-white max-w-xs">
                            {event.details ? (
                              <details className="cursor-pointer group">
                                <summary className="text-blue-600 dark:text-blue-400 hover:text-blue-800 dark:hover:text-blue-300 flex items-center gap-1 text-xs font-medium">
                                  <Info className="h-3 w-3" />
                                  Show details
                                </summary>
                                <pre className="mt-2 text-xs bg-gray-100 dark:bg-gray-950 p-2 rounded overflow-auto max-h-32 border border-gray-200 dark:border-gray-700">
                                  {JSON.stringify(event.details, null, 2)}
                                </pre>
                              </details>
                            ) : (
                              <span className="text-gray-500 dark:text-gray-400 text-xs italic">
                                No details
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="px-6 py-4 whitespace-nowrap">
                          {event.details?.frame ? (
                            <div
                              className="group relative cursor-pointer inline-block"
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
                                className="w-16 h-12 object-cover rounded-md border border-gray-200 dark:border-gray-700 shadow-sm hover:opacity-90 transition-opacity"
                                showBoundingBoxes={false}
                              />
                              <div className="absolute inset-0 flex items-center justify-center opacity-0 group-hover:opacity-100 transition-opacity bg-black/30 rounded-md">
                                <Maximize2 className="h-4 w-4 text-white drop-shadow-md" />
                              </div>
                            </div>
                          ) : (
                            <div className="w-16 h-12 bg-gray-100 dark:bg-gray-800 rounded-md border border-gray-200 dark:border-gray-700 flex items-center justify-center">
                              <span className="text-gray-400 dark:text-gray-500 text-xs">None</span>
                            </div>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {renderPagination()}

            {!loading && hasMore && filteredAndPaginatedEvents.length > 0 && (
              <div className="flex justify-center mt-6 pb-6">
                <Button
                  onClick={loadMoreEvents}
                  disabled={loadingMore}
                  variant="outline"
                  className="gap-2"
                >
                  {loadingMore ? (
                    <>
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-600 dark:border-blue-400"></div>
                      Loading...
                    </>
                  ) : (
                    <>
                      <RefreshCw className="h-4 w-4" />
                      Load older events
                    </>
                  )}
                </Button>
              </div>
            )}
          </CardContent>
        </Card>
      )}

      {(searchTerm ||
        filterCamera ||
        filterObjectClass ||
        dateFrom ||
        dateTo) && (
        <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg p-4 flex items-center">
          <Info className="text-blue-500 dark:text-blue-400 h-5 w-5 mr-3" />
          <div>
            <h3 className="text-sm font-medium text-blue-800 dark:text-blue-200">
              Active filters
            </h3>
            <div className="mt-1 text-sm text-blue-700 dark:text-blue-300 flex flex-wrap gap-2">
              {searchTerm && <Badge variant="secondary">Search: {searchTerm}</Badge>}
              {filterCamera && <Badge variant="secondary">Camera: {filterCamera}</Badge>}
              {filterObjectClass && <Badge variant="secondary">Type: {filterObjectClass}</Badge>}
              {dateFrom && <Badge variant="secondary">From: {dateFrom}</Badge>}
              {dateTo && <Badge variant="secondary">To: {dateTo}</Badge>}
            </div>
          </div>
        </div>
      )}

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

export default EventsPage;




