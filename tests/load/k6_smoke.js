// Нагрузочный тест TripFlow (НФТ-17..НФТ-19): чтение API под 10 VU.
// Запуск (сервер на хосте, k6 в Docker):
//   docker run --rm -i -v "<repo>/tests/load:/scripts" grafana/k6 run \
//     -e BASE_URL=http://host.docker.internal:8000 -e ORIGIN=http://localhost:8000 /scripts/k6_smoke.js
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'http://host.docker.internal:8000';
const ORIGIN = __ENV.ORIGIN || 'http://localhost:8000';

export const options = {
  scenarios: {
    reads: {
      executor: 'constant-vus',
      vus: 10,
      duration: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<4000', 'p(99)<8000'],
  },
};

export function setup() {
  const suffix = `${Date.now()}`;
  const login = `k6_${suffix}`;
  const email = `${login}@example.com`;
  const csrf = `k6csrf${suffix}`;
  const password = 'SuperSecret123!';
  const headers = {
    'Content-Type': 'application/json',
    Origin: ORIGIN,
    'X-CSRF-Token': csrf,
    Cookie: `tf_csrf=${csrf}`,
  };

  const reg = http.post(
    `${BASE}/api/v1/auth/register`,
    JSON.stringify({ email, login, password }),
    { headers },
  );
  if (reg.status !== 201) {
    throw new Error(`register failed: ${reg.status} ${reg.body}`);
  }

  const loginRes = http.post(
    `${BASE}/api/v1/auth/login`,
    JSON.stringify({ login, password }),
    { headers },
  );
  if (loginRes.status !== 200) {
    throw new Error(`login failed: ${loginRes.status} ${loginRes.body}`);
  }
  const setCookie = loginRes.headers['Set-Cookie'] || '';
  const match = /__Host-tf_sid=([^;]+)/.exec(setCookie);
  const sid = match ? match[1] : '';
  if (!sid) {
    throw new Error('session cookie not found');
  }

  const tripHeaders = { ...headers, Cookie: `__Host-tf_sid=${sid}; tf_csrf=${csrf}` };
  const trip = http.post(
    `${BASE}/api/v1/trips`,
    JSON.stringify({
      title: 'Нагрузочный тест',
      cityName: 'Rome, Italy',
      cityLat: 41.8902,
      cityLon: 12.4922,
      startDate: '2026-05-15',
      endDate: '2026-05-18',
    }),
    { headers: tripHeaders },
  );
  if (trip.status !== 201) {
    throw new Error(`create trip failed: ${trip.status} ${trip.body}`);
  }
  const tripId = JSON.parse(trip.body).id;
  return { sid, tripId };
}

export default function (data) {
  const health = http.get(`${BASE}/health/live`);
  check(health, { 'health/live = 200': (r) => r.status === 200 });

  const auth = { Cookie: `__Host-tf_sid=${data.sid}` };
  const trips = http.get(`${BASE}/api/v1/trips?page=1`, { headers: auth });
  check(trips, { 'GET /trips = 200': (r) => r.status === 200 });

  const day = http.get(`${BASE}/api/v1/trips/${data.tripId}/days/2026-05-15`, {
    headers: auth,
  });
  check(day, { 'GET /days/:date = 200': (r) => r.status === 200 });

  sleep(1);
}
