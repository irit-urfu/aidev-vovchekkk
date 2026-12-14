import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import maplibregl from 'maplibre-gl';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { AlertBanner, Badge, Button, ErrorDialog, notify, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import { IconRefresh, IconWifi } from '../shared/icons';
import { dayNumber, formatDayShort } from '../shared/format';
import type { ActivityItem, DayResponse, TripCard } from '../shared/types';

const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';
const MIN_POI_ZOOM = 13;
const ROUTE_COLOR = '#1f6f5c';

function hasWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas');
    return Boolean(canvas.getContext('webgl2') || canvas.getContext('webgl'));
  } catch {
    return false;
  }
}

const PREVIEW_WIDTH = 300;
const PREVIEW_HEIGHT = 196;
const PREVIEW_GAP = 22;
const PREVIEW_MARGIN = 12;

function computePreviewPosition(
  markerX: number,
  markerY: number,
  width: number,
  height: number,
): { left: number; top: number } {
  const maxLeft = Math.max(PREVIEW_MARGIN, width - PREVIEW_WIDTH - PREVIEW_MARGIN);
  const maxTop = Math.max(PREVIEW_MARGIN, height - PREVIEW_HEIGHT - PREVIEW_MARGIN);
  const fitsRight = markerX + PREVIEW_GAP + PREVIEW_WIDTH <= width - PREVIEW_MARGIN;
  const fitsLeft = markerX - PREVIEW_GAP - PREVIEW_WIDTH >= PREVIEW_MARGIN;
  if (fitsRight || fitsLeft) {
    const left = fitsRight
      ? markerX + PREVIEW_GAP
      : markerX - PREVIEW_GAP - PREVIEW_WIDTH;
    const top = Math.max(PREVIEW_MARGIN, Math.min(maxTop, Math.round(markerY - 44)));
    return { left: Math.round(left), top };
  }
  const left = Math.max(
    PREVIEW_MARGIN,
    Math.min(maxLeft, Math.round(markerX - PREVIEW_WIDTH / 2)),
  );
  const preferTop = markerY - PREVIEW_GAP - PREVIEW_HEIGHT;
  const top =
    preferTop >= PREVIEW_MARGIN
      ? Math.round(preferTop)
      : Math.min(maxTop, Math.round(markerY + PREVIEW_GAP));
  return { left, top };
}

function projectPoints(activities: ActivityItem[]): { x: number; y: number }[] {
  if (activities.length === 0) {
    return [];
  }
  const lons = activities.map((item) => item.lon);
  const lats = activities.map((item) => item.lat);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const spanLon = Math.max(maxLon - minLon, 0.005);
  const spanLat = Math.max(maxLat - minLat, 0.005);
  return activities.map((item) => ({
    x: 20 + ((item.lon - minLon) / spanLon) * 60,
    y: 78 - ((item.lat - minLat) / spanLat) * 56,
  }));
}

export interface MapViewport {
  zoom: number;
  bbox: string;
}

function viewportFromCenter(lon: number, lat: number, zoom: number): MapViewport {
  const halfSpan = Math.max(0.01, Math.min(0.4, 360 / Math.pow(2, zoom + 4)));
  const minLon = (lon - halfSpan).toFixed(6);
  const minLat = Math.max(-85, lat - halfSpan).toFixed(6);
  const maxLon = (lon + halfSpan).toFixed(6);
  const maxLat = Math.min(85, lat + halfSpan).toFixed(6);
  return { zoom, bbox: `${minLon},${minLat},${maxLon},${maxLat}` };
}

export function MapPanel(props: {
  trip: TripCard;
  day: DayResponse | null;
  selectedActivityId: string | null;
  onSelectActivity: (activityId: string | null) => void;
  onChanged: () => Promise<void>;
  embedded?: boolean;
  onOpenSchedule?: () => void;
  onViewportChange?: (viewport: MapViewport) => void;
}): ReactElement {
  const {
    trip,
    day,
    selectedActivityId,
    onSelectActivity,
    onChanged,
    embedded = false,
    onOpenSchedule,
    onViewportChange,
  } = props;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<{ id: string; marker: maplibregl.Marker; element: HTMLButtonElement }[]>([]);
  const selectedIdRef = useRef<string | null>(selectedActivityId);
  const selectedCoordsRef = useRef<[number, number] | null>(null);
  const onSelectRef = useRef(onSelectActivity);
  const onViewportRef = useRef(onViewportChange);
  const [degraded, setDegraded] = useState<boolean>(() => !hasWebGL());
  const [offlineMap, setOfflineMap] = useState<boolean>(() => !navigator.onLine);
  const [fallbackZoom, setFallbackZoom] = useState<number>(MIN_POI_ZOOM);
  const [retryKey, setRetryKey] = useState(0);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);
  const [previewPos, setPreviewPos] = useState<{ left: number; top: number } | null>(null);

  const syncPreviewPosition = useCallback((): void => {
    const coords = selectedCoordsRef.current;
    const map = mapRef.current;
    const container = containerRef.current;
    if (coords === null || map === null || container === null || degraded || offlineMap) {
      setPreviewPos(null);
      return;
    }
    const point = map.project(coords);
    setPreviewPos(
      computePreviewPosition(
        point.x,
        point.y,
        container.clientWidth,
        container.clientHeight,
      ),
    );
  }, [degraded, offlineMap]);

  useEffect(() => {
    selectedIdRef.current = selectedActivityId;
  }, [selectedActivityId]);

  useEffect(() => {
    onSelectRef.current = onSelectActivity;
  }, [onSelectActivity]);

  useEffect(() => {
    onViewportRef.current = onViewportChange;
  }, [onViewportChange]);

  const emitMapViewport = useCallback((map: maplibregl.Map): void => {
    const bounds = map.getBounds();
    const sw = bounds.getSouthWest();
    const ne = bounds.getNorthEast();
    onViewportRef.current?.({
      zoom: map.getZoom(),
      bbox: `${sw.lng.toFixed(6)},${sw.lat.toFixed(6)},${ne.lng.toFixed(6)},${ne.lat.toFixed(6)}`,
    });
  }, []);

  useEffect(() => {
    if (!degraded || offlineMap) {
      return;
    }
    onViewportRef.current?.(viewportFromCenter(trip.cityLon, trip.cityLat, fallbackZoom));
  }, [degraded, offlineMap, trip.cityLat, trip.cityLon, fallbackZoom]);

  useEffect(() => {
    const onOffline = (): void => setOfflineMap(true);
    const onOnline = (): void => setOfflineMap(false);
    window.addEventListener('offline', onOffline);
    window.addEventListener('online', onOnline);
    return () => {
      window.removeEventListener('offline', onOffline);
      window.removeEventListener('online', onOnline);
    };
  }, []);

  useEffect(() => {
    if (offlineMap || degraded) {
      return;
    }
    const container = containerRef.current;
    if (container === null || mapRef.current !== null) {
      return;
    }
    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container,
        style: STYLE_URL,
        center: [trip.cityLon, trip.cityLat],
        zoom: MIN_POI_ZOOM,
      });
    } catch {
      setDegraded(true);
      return;
    }
    map.on('load', () => {
      emitMapViewport(map);
      syncPreviewPosition();
    });
    map.on('move', syncPreviewPosition);
    map.on('moveend', () => {
      emitMapViewport(map);
      syncPreviewPosition();
    });
    map.on('zoomend', () => {
      emitMapViewport(map);
      syncPreviewPosition();
    });
    map.on('resize', syncPreviewPosition);
    map.on('error', () => {
      if (!navigator.onLine) {
        setOfflineMap(true);
      } else {
        setDegraded(true);
      }
    });
    mapRef.current = map;
    emitMapViewport(map);
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [trip.cityLat, trip.cityLon, offlineMap, degraded, retryKey, emitMapViewport, syncPreviewPosition]);

  const activities = day?.activities ?? [];

  const fitBounds = useCallback((): void => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    if (activities.length === 0) {
      map.jumpTo({ center: [trip.cityLon, trip.cityLat], zoom: MIN_POI_ZOOM });
      emitMapViewport(map);
      return;
    }
    const coordinates = activities.map(
      (activity) => [activity.lon, activity.lat] as [number, number],
    );
    const bounds = coordinates.reduce(
      (acc, point) => acc.extend(point),
      new maplibregl.LngLatBounds(coordinates[0], coordinates[0]),
    );
    map.fitBounds(bounds, { padding: 40, maxZoom: 14 });
  }, [activities, trip.cityLon, trip.cityLat, emitMapViewport]);

  useEffect(() => {
    const map = mapRef.current;
    if (map === null || degraded || offlineMap) {
      return;
    }
    const apply = (): void => {
      markersRef.current.forEach((item) => item.marker.remove());
      markersRef.current = activities.map((activity, index) => {
        const element = document.createElement('button');
        element.type = 'button';
        element.className =
          selectedIdRef.current === activity.id ? 'marker marker--active' : 'marker';
        element.textContent = String(index + 1);
        element.setAttribute('aria-label', activity.placeName);
        element.addEventListener('click', (event) => {
          event.stopPropagation();
          onSelectRef.current(selectedIdRef.current === activity.id ? null : activity.id);
        });
        const marker = new maplibregl.Marker({ element })
          .setLngLat([activity.lon, activity.lat])
          .addTo(map);
        return { id: activity.id, marker, element };
      });

      const coordinates = activities.map(
        (activity) => [activity.lon, activity.lat] as [number, number],
      );
      const feature: GeoJSON.Feature = {
        type: 'Feature',
        properties: {},
        geometry: { type: 'LineString', coordinates },
      };
      const source = map.getSource('route') as maplibregl.GeoJSONSource | undefined;
      if (source !== undefined) {
        source.setData(feature);
      } else {
        map.addSource('route', { type: 'geojson', data: feature });
        map.addLayer({
          id: 'route-line',
          type: 'line',
          source: 'route',
          paint: { 'line-color': ROUTE_COLOR, 'line-width': 4, 'line-opacity': 0.9 },
          layout: { 'line-cap': 'round', 'line-join': 'round' },
        });
      }
      if (coordinates.length > 0) {
        const bounds = coordinates.reduce(
          (acc, point) => acc.extend(point),
          new maplibregl.LngLatBounds(coordinates[0], coordinates[0]),
        );
        map.fitBounds(bounds, { padding: 40, maxZoom: 14 });
      } else {
        map.jumpTo({ center: [trip.cityLon, trip.cityLat], zoom: MIN_POI_ZOOM });
      }
      emitMapViewport(map);
    };

    if (map.isStyleLoaded()) {
      apply();
    } else {
      map.once('load', apply);
    }
  }, [activities, trip.cityLat, trip.cityLon, degraded, offlineMap, emitMapViewport]);

  useEffect(() => {
    markersRef.current.forEach(({ id, element }) => {
      element.classList.toggle('marker--active', id === selectedActivityId);
    });
  }, [selectedActivityId, degraded]);

  const selectedActivity = useMemo(
    () => activities.find((item) => item.id === selectedActivityId) ?? null,
    [activities, selectedActivityId],
  );

  useEffect(() => {
    selectedCoordsRef.current =
      selectedActivity !== null ? [selectedActivity.lon, selectedActivity.lat] : null;
    syncPreviewPosition();
  }, [selectedActivity, syncPreviewPosition]);

  const removeSelected = async (): Promise<void> => {
    if (day === null || selectedActivity === null) {
      return;
    }
    setPending(true);
    try {
      await api.deleteActivity(trip.id, day.dayDate, selectedActivity.id, day.dayVersion);
      onSelectActivity(null);
      notify('success', t('toastActivityDeleted'));
      await onChanged();
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const fallbackPoints = useMemo(() => projectPoints(activities), [activities]);

  return (
    <div className={embedded ? 'map-wrap' : 'map-wrap map-wrap--full'}>
      {degraded && !offlineMap ? (
        <AlertBanner tone="warning" fullWidth>
          {t('mapDegradedBanner')}
        </AlertBanner>
      ) : null}

      {offlineMap ? (
        <div className="map-offline-overlay">
          <div className="map-offline-card">
            <span className="map-offline-card__icon">
              <IconWifi size={28} />
            </span>
            <h2 className="h2">{t('mapUnavailableTitle')}</h2>
            <p className="secondary" style={{ margin: 0 }}>
              {t('mapUnavailableBody')}
            </p>
            <Button
              variant="outline"
              onClick={() => {
                setOfflineMap(!navigator.onLine);
                setDegraded(!hasWebGL());
                setRetryKey((prev) => prev + 1);
              }}
            >
              <IconRefresh size={16} />
              <span>{t('mapRetry')}</span>
            </Button>
          </div>
        </div>
      ) : degraded ? (
        <div className="map-grid-fallback" onClick={() => onSelectActivity(null)}>
          {fallbackPoints.length > 1 ? (
            <svg
              viewBox="0 0 100 100"
              preserveAspectRatio="none"
              style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}
              aria-hidden="true"
            >
              <polyline
                fill="none"
                stroke={ROUTE_COLOR}
                strokeWidth="0.7"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={fallbackPoints.map((pt) => `${pt.x},${pt.y}`).join(' ')}
              />
            </svg>
          ) : null}
          {activities.map((activity, index) => {
            const point = fallbackPoints[index];
            const active = selectedActivityId === activity.id;
            return (
              <button
                key={activity.id}
                type="button"
                className={active ? 'marker marker--active' : 'marker'}
                style={{
                  position: 'absolute',
                  left: `${point.x}%`,
                  top: `${point.y}%`,
                  transform: 'translate(-50%, -50%)',
                }}
                aria-label={activity.placeName}
                onClick={(event) => {
                  event.stopPropagation();
                  onSelectActivity(active ? null : activity.id);
                }}
              >
                {index + 1}
              </button>
            );
          })}
          <div className="map-controls" onClick={(event) => event.stopPropagation()}>
            <button
              type="button"
              className="map-ctrl"
              aria-label={t('zoomInMap')}
              disabled={fallbackZoom >= 18}
              onClick={() => setFallbackZoom((prev) => Math.min(18, prev + 1))}
            >
              +
            </button>
            <button
              type="button"
              className="map-ctrl"
              aria-label={t('zoomOutMap')}
              disabled={fallbackZoom <= 10}
              onClick={() => setFallbackZoom((prev) => Math.max(10, prev - 1))}
            >
              −
            </button>
            <button
              type="button"
              className="map-fit"
              onClick={() => {
                setFallbackZoom(MIN_POI_ZOOM);
                onSelectActivity(null);
              }}
            >
              {t('fitBounds')}
            </button>
          </div>
        </div>
      ) : (
        <>
          <div ref={containerRef} className="map-canvas" />
          <div className="map-controls">
            <button
              type="button"
              className="map-ctrl"
              aria-label={t('zoomInMap')}
              onClick={() => mapRef.current?.zoomIn()}
            >
              +
            </button>
            <button
              type="button"
              className="map-ctrl"
              aria-label={t('zoomOutMap')}
              onClick={() => mapRef.current?.zoomOut()}
            >
              −
            </button>
            <button type="button" className="map-fit" onClick={fitBounds}>
              {t('fitBounds')}
            </button>
          </div>
        </>
      )}

      {!embedded && day !== null ? (
        <div className="map-overlay" style={degraded ? { top: 72 } : undefined}>
          <div className="section-head">
            <span style={{ fontSize: 16, lineHeight: '23px', fontWeight: 600 }}>
              {t('day')} {dayNumber(trip.days, day.dayDate)} · {formatDayShort(day.dayDate)}
            </span>
            <span className="muted" style={{ fontSize: 12, lineHeight: '17px' }}>
              {day.activities.length} / 100
            </span>
          </div>
          {day.activities.map((activity, index) => (
            <button
              type="button"
              className={
                selectedActivityId === activity.id
                  ? 'map-overlay__row map-overlay__row--active'
                  : 'map-overlay__row'
              }
              key={activity.id}
              onClick={() =>
                onSelectActivity(selectedActivityId === activity.id ? null : activity.id)
              }
            >
              <span className="map-overlay__num">{index + 1}</span>
              <span
                className="grow"
                style={{
                  fontSize: 13,
                  lineHeight: '19px',
                  fontWeight: 500,
                  color: 'var(--ink)',
                  overflow: 'hidden',
                  textOverflow: 'ellipsis',
                  whiteSpace: 'nowrap',
                }}
              >
                {activity.placeName}
              </span>
              <span className="mono secondary" style={{ fontSize: 12, lineHeight: '17px' }}>
                {activity.visitTime ?? '—'}
              </span>
            </button>
          ))}
          {onOpenSchedule !== undefined ? (
            <Button variant="outline" block onClick={onOpenSchedule}>
              <span>{t('openSchedule')}</span>
            </Button>
          ) : null}
        </div>
      ) : null}

      {selectedActivity !== null && day !== null ? (
        <div
          className="map-preview"
          style={
            previewPos !== null
              ? { left: previewPos.left, top: previewPos.top, bottom: 'auto' }
              : embedded
                ? { left: 24, top: 'auto', bottom: 24 }
                : undefined
          }
        >
          <div>
            <Badge tone={selectedActivity.origin === 'poi' ? 'pine' : 'moss'}>
              {selectedActivity.origin === 'poi' ? t('poi') : t('customPlace')}
            </Badge>
          </div>
          <div style={{ fontSize: 16, lineHeight: '23px', fontWeight: 600, color: 'var(--ink)' }}>
            {selectedActivity.placeName}
          </div>
          {selectedActivity.address !== null && selectedActivity.address !== '' ? (
            <div className="muted" style={{ fontSize: 12, lineHeight: '17px' }}>
              {selectedActivity.address}
            </div>
          ) : null}
          <div className="secondary" style={{ fontSize: 12, lineHeight: '17px' }}>
            {t('activityOrderLine', {
              time: selectedActivity.visitTime ?? '—',
              order: selectedActivity.sortOrder,
            })}
          </div>
          <div className="row" style={{ gap: 8, marginTop: 4 }}>
            <Button variant="outline" onClick={onOpenSchedule ?? (() => onSelectActivity(null))}>
              <span>{onOpenSchedule !== undefined ? t('inScheduleBtn') : t('close')}</span>
            </Button>
            <Button variant="ghost" disabled={pending} onClick={() => void removeSelected()}>
              <span>{t('remove')}</span>
            </Button>
          </div>
        </div>
      ) : null}

      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
