import { useEffect, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import maplibregl from 'maplibre-gl';
import { api } from '../shared/api';
import { t } from '../shared/i18n';
import { Button, ErrorDialog, toUiError } from '../shared/ui';
import type { UiError } from '../shared/ui';
import type { DayResponse, PoiItem, TripCard } from '../shared/types';

const STYLE_URL = 'https://tiles.openfreemap.org/styles/liberty';
const MIN_POI_ZOOM = 13;

export function MapPanel(props: {
  trip: TripCard;
  day: DayResponse;
  onChanged: () => Promise<void>;
}): ReactElement {
  const { trip, day, onChanged } = props;
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [degraded, setDegraded] = useState(false);
  const [zoom, setZoom] = useState(MIN_POI_ZOOM);
  const [pois, setPois] = useState<PoiItem[]>([]);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<UiError | null>(null);

  useEffect(() => {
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
    map.on('error', () => setDegraded(true));
    map.on('zoom', () => setZoom(map.getZoom()));
    mapRef.current = map;
    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, [trip.cityLat, trip.cityLon]);

  useEffect(() => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    const apply = (): void => {
      markersRef.current.forEach((marker) => marker.remove());
      markersRef.current = day.activities.map((activity) =>
        new maplibregl.Marker()
          .setLngLat([activity.lon, activity.lat])
          .setPopup(new maplibregl.Popup().setText(activity.placeName))
          .addTo(map),
      );
      const coordinates = day.activities.map(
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
          paint: { 'line-color': '#2f5d50', 'line-width': 3 },
        });
      }
      if (coordinates.length > 0) {
        const bounds = coordinates.reduce(
          (acc, point) => acc.extend(point),
          new maplibregl.LngLatBounds(coordinates[0], coordinates[0]),
        );
        map.fitBounds(bounds, { padding: 40, maxZoom: 14 });
      } else {
        map.flyTo({ center: [trip.cityLon, trip.cityLat], zoom: MIN_POI_ZOOM });
      }
    };
    if (map.loaded()) {
      apply();
    } else {
      map.once('load', apply);
    }
  }, [day, trip.cityLat, trip.cityLon]);

  const searchPois = async (): Promise<void> => {
    const map = mapRef.current;
    if (map === null) {
      return;
    }
    if (map.getZoom() < MIN_POI_ZOOM) {
      setError({ message: t('zoomIn') });
      return;
    }
    const bounds = map.getBounds();
    const bbox = `${bounds.getWest()},${bounds.getSouth()},${bounds.getEast()},${bounds.getNorth()}`;
    setPending(true);
    setError(null);
    try {
      const result = await api.pois(trip.id, bbox);
      setPois(result.items);
    } catch (caught) {
      setError(toUiError(caught));
    } finally {
      setPending(false);
    }
  };

  const addPoi = (poi: PoiItem): void => {
    const key = globalThis.crypto?.randomUUID?.() ?? String(Date.now());
    setPending(true);
    setError(null);
    api
      .addActivity(
        trip.id,
        day.dayDate,
        { poiToken: poi.poiToken, expectedDayVersion: day.dayVersion },
        key,
      )
      .then(() => onChanged())
      .catch((caught) => setError(toUiError(caught)))
      .finally(() => setPending(false));
  };

  const activityList = (
    <div className="trip-list">
      {day.activities.length === 0 ? (
        <p className="muted">{t('noActivities')}</p>
      ) : (
        day.activities.map((activity) => (
          <div className="row" key={activity.id} style={{ justifyContent: 'space-between' }}>
            <span>
              {activity.sortOrder}. {activity.placeName}
            </span>
            <span className="badge">{activity.visitTime ?? '—'}</span>
          </div>
        ))
      )}
    </div>
  );

  if (degraded) {
    return (
      <div className="card grid">
        <p className="muted">{t('mapUnavailable')}</p>
        {activityList}
      </div>
    );
  }

  return (
    <div className="grid">
      <div ref={containerRef} className="map-container" />
      <div className="row">
        <Button disabled={pending} onClick={() => void searchPois()}>
          {t('searchPois')}
        </Button>
        <span className="muted">zoom: {zoom.toFixed(1)}</span>
      </div>
      {zoom < MIN_POI_ZOOM ? <p className="muted">{t('zoomIn')}</p> : null}
      {pois.length > 0 ? (
        <div className="trip-list">
          {pois.map((poi) => (
            <div className="row" key={poi.osmId} style={{ justifyContent: 'space-between' }}>
              <span>
                {poi.name} {poi.isOutsideCity ? <span className="badge">{t('map')}</span> : null}
              </span>
              <Button disabled={pending} onClick={() => addPoi(poi)}>
                {t('addActivity')}
              </Button>
            </div>
          ))}
        </div>
      ) : null}
      {activityList}
      <ErrorDialog error={error} onClose={() => setError(null)} />
    </div>
  );
}
