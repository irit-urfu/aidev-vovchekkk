import { t } from './i18n';
import type {
  AddActivityPayload,
  CreateTripPayload,
  DayResponse,
  GeoCity,
  IncomingInviteItem,
  MembersResponse,
  PlaceItem,
  PoiItem,
  TripCard,
  TripListResponse,
  User,
} from './types';

export interface ApiErrorBody {
  error: string;
  message: string;
  requestId?: string;
  fields?: { field: string; message: string }[];
  currentDayVersion?: number;
  retryAfterSeconds?: number;
}

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly fields?: { field: string; message: string }[];
  readonly currentDayVersion?: number;
  readonly retryAfterSeconds?: number;

  constructor(status: number, body: ApiErrorBody, retryAfterHeader?: string | null) {
    super(body.message || t('requestFailed'));
    this.name = 'ApiError';
    this.status = status;
    this.code = body.error || 'ERROR';
    this.requestId = body.requestId;
    this.fields = body.fields;
    this.currentDayVersion = body.currentDayVersion;
    const headerSeconds =
      retryAfterHeader !== undefined && retryAfterHeader !== null ? Number(retryAfterHeader) : NaN;
    if (typeof body.retryAfterSeconds === 'number' && Number.isFinite(body.retryAfterSeconds)) {
      this.retryAfterSeconds = body.retryAfterSeconds;
    } else if (Number.isFinite(headerSeconds) && headerSeconds > 0) {
      this.retryAfterSeconds = Math.ceil(headerSeconds);
    }
  }
}

function readCookie(name: string): string | null {
  const escaped = name.replace(/([.*+?^${}()|[\]\\])/g, '\\$1');
  const match = document.cookie.match(new RegExp('(?:^|; )' + escaped + '=([^;]*)'));
  return match ? decodeURIComponent(match[1]) : null;
}

async function apiRequest<T>(
  method: string,
  path: string,
  body?: unknown,
  extraHeaders?: Record<string, string>,
): Promise<T> {
  const headers: Record<string, string> = { ...extraHeaders };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (method !== 'GET') {
    const csrf = readCookie('tf_csrf');
    if (csrf !== null) {
      headers['X-CSRF-Token'] = csrf;
    }
  }
  const response = await fetch(`/api/v1${path}`, {
    method,
    headers,
    credentials: 'include',
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) {
    return undefined as T;
  }
  const data: unknown = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new ApiError(response.status, data as ApiErrorBody, response.headers.get('Retry-After'));
  }
  return data as T;
}

export const api = {
  me: () => apiRequest<User>('GET', '/me'),
  login: (login: string, password: string) =>
    apiRequest<{ user: User }>('POST', '/auth/login', { login, password }),
  register: (email: string, login: string, password: string) =>
    apiRequest<User>('POST', '/auth/register', { email, login, password }),
  logout: () => apiRequest<{ status: string }>('POST', '/auth/logout'),

  listTrips: (page = 1, q = '') => {
    const params = new URLSearchParams({ page: String(page) });
    if (q.trim() !== '') {
      params.set('q', q.trim());
    }
    return apiRequest<TripListResponse>('GET', `/trips?${params.toString()}`);
  },
  createTrip: (payload: CreateTripPayload) => apiRequest<TripCard>('POST', '/trips', payload),
  getTrip: (tripId: string) => apiRequest<TripCard>('GET', `/trips/${tripId}`),
  renameTrip: (tripId: string, title: string, expectedVersion: number) =>
    apiRequest<TripCard>('PATCH', `/trips/${tripId}`, { title, expectedVersion }),
  deleteTrip: (tripId: string) => apiRequest<void>('DELETE', `/trips/${tripId}`),
  geoCities: (q: string) =>
    apiRequest<{ items: GeoCity[] }>('GET', `/geo/cities?q=${encodeURIComponent(q)}`),

  getDay: (tripId: string, date: string) =>
    apiRequest<DayResponse>('GET', `/trips/${tripId}/days/${date}`),
  addActivity: (
    tripId: string,
    date: string,
    payload: AddActivityPayload,
    idempotencyKey?: string,
  ) =>
    apiRequest<{ dayVersion: number; activity: unknown }>(
      'POST',
      `/trips/${tripId}/days/${date}/activities`,
      payload,
      idempotencyKey === undefined ? undefined : { 'Idempotency-Key': idempotencyKey },
    ),
  reorder: (tripId: string, date: string, activityIds: string[], expectedDayVersion: number) =>
    apiRequest<DayResponse>('PUT', `/trips/${tripId}/days/${date}/activities/reorder`, {
      activityIds,
      expectedDayVersion,
    }),
  updateVisitTime: (
    tripId: string,
    date: string,
    activityId: string,
    visitTime: string | null,
    expectedDayVersion: number,
  ) =>
    apiRequest<{ dayVersion: number; activity: unknown }>(
      'PATCH',
      `/trips/${tripId}/days/${date}/activities/${activityId}`,
      { visitTime, expectedDayVersion },
    ),
  deleteActivity: (tripId: string, date: string, activityId: string, expectedDayVersion: number) =>
    apiRequest<DayResponse>(
      'DELETE',
      `/trips/${tripId}/days/${date}/activities/${activityId}?expectedDayVersion=${expectedDayVersion}`,
    ),

  members: (tripId: string) => apiRequest<MembersResponse>('GET', `/trips/${tripId}/members`),
  createInvite: (tripId: string, login: string) =>
    apiRequest<unknown>('POST', `/trips/${tripId}/invites`, { login }),
  removeMember: (tripId: string, userId: string) =>
    apiRequest<void>('DELETE', `/trips/${tripId}/members/${userId}`),
  leaveTrip: (tripId: string) => apiRequest<void>('DELETE', `/trips/${tripId}/members/me`),
  invites: () => apiRequest<{ items: IncomingInviteItem[] }>('GET', '/invites'),
  acceptInvite: (inviteId: string) =>
    apiRequest<unknown>('POST', `/invites/${inviteId}/accept`),
  rejectInvite: (inviteId: string) =>
    apiRequest<unknown>('POST', `/invites/${inviteId}/reject`),
  revokeInvite: (inviteId: string) =>
    apiRequest<unknown>('POST', `/invites/${inviteId}/revoke`),

  places: (tripId: string, q = '') => {
    const params = new URLSearchParams();
    if (q.trim() !== '') {
      params.set('q', q.trim());
    }
    const suffix = params.toString();
    return apiRequest<{ items: PlaceItem[] }>(
      'GET',
      `/trips/${tripId}/places${suffix === '' ? '' : `?${suffix}`}`,
    );
  },
  createPlace: (tripId: string, name: string, lat: number, lon: number) =>
    apiRequest<PlaceItem>('POST', `/trips/${tripId}/places`, { name, lat, lon }),
  deletePlace: (tripId: string, placeId: string) =>
    apiRequest<void>('DELETE', `/trips/${tripId}/places/${placeId}`),
  pois: (tripId: string, bbox: string) =>
    apiRequest<{ items: PoiItem[] }>('GET', `/trips/${tripId}/pois?bbox=${bbox}`),
};
