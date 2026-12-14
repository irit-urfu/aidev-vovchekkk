export interface User {
  id: string;
  login: string;
  email: string;
}

export interface GeoCity {
  name: string;
  lat: number;
  lon: number;
}

export interface TripCard {
  id: string;
  title: string;
  cityName: string;
  cityLat: number;
  cityLon: number;
  startDate: string;
  endDate: string;
  version: number;
  role: 'owner' | 'editor';
  days: string[];
}

export interface TripListItem {
  id: string;
  title: string;
  cityName: string;
  startDate: string;
  endDate: string;
  version: number;
  role: 'owner' | 'editor';
  memberLogins?: string[];
  ownerLogin?: string | null;
}

export interface TripListResponse {
  items: TripListItem[];
  page: number;
  total: number;
}

export interface CreateTripPayload {
  title: string;
  cityName: string;
  cityLat: number;
  cityLon: number;
  startDate: string;
  endDate: string;
}

export interface ActivityItem {
  id: string;
  placeId: string;
  sortOrder: number;
  visitTime: string | null;
  placeName: string;
  origin: 'poi' | 'custom';
  lat: number;
  lon: number;
  address: string | null;
  isOutsideCity: boolean;
}

export interface DayResponse {
  tripId: string;
  dayDate: string;
  dayVersion: number;
  activities: ActivityItem[];
}

export interface PlaceItem {
  id: string;
  origin: 'poi' | 'custom';
  name: string;
  lat: number;
  lon: number;
  address: string | null;
  isOutsideCity: boolean;
  isUsed: boolean;
}

export interface PoiItem {
  osmId: string;
  name: string;
  lat: number;
  lon: number;
  address: string | null;
  isOutsideCity: boolean;
  poiToken: string;
}

export interface MemberItem {
  userId: string;
  login: string;
  role: 'owner' | 'editor';
}

export interface PendingInviteItem {
  id: string;
  inviteeLogin: string;
  status: string;
}

export interface MembersResponse {
  members: MemberItem[];
  invites: PendingInviteItem[] | null;
}

export interface IncomingInviteItem {
  inviteId: string;
  tripId: string;
  tripTitle: string;
  city: string;
  startDate: string;
  endDate: string;
  ownerLogin: string;
  expiresAt?: string;
}

export interface AddActivityPayload {
  placeId?: string;
  poiToken?: string;
  visitTime?: string | null;
  expectedDayVersion: number;
}
