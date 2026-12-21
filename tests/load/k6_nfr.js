import http from 'k6/http';
import { check, sleep } from 'k6';
import { Trend } from 'k6/metrics';

const BASE = __ENV.BASE_URL || 'http://host.docker.internal:8000';
const ORIGIN = __ENV.ORIGIN || 'http://localhost:8000';
const VUS = Number(__ENV.VUS || '10');
const DURATION = __ENV.DURATION || '30s';
const ITERATIONS = Number(__ENV.ITERATIONS || '0');
const SLEEP_SECONDS = Number(__ENV.SLEEP_SECONDS || '1.0');
const DO_MUTATE = __ENV.MUTATE === '1';
const INCLUDE_STATIC = __ENV.INCLUDE_STATIC === '1';

const meTrend = new Trend('me_duration', true);
const scheduleTrend = new Trend('schedule_duration', true);
const mutationTrend = new Trend('mutation_duration', true);

export const options = {
  scenarios:
    ITERATIONS > 0
      ? {
          load: {
            executor: 'shared-iterations',
            vus: VUS,
            iterations: ITERATIONS,
            maxDuration: '5m',
          },
        }
      : {
          load: {
            executor: 'constant-vus',
            vus: VUS,
            duration: DURATION,
          },
        },
  thresholds: DO_MUTATE
    ? {
        http_req_failed: ['rate==0'],
        me_duration: ['p(95)<3000', 'p(99)<6000'],
        schedule_duration: ['p(95)<4000', 'p(99)<8000'],
        mutation_duration: ['p(95)<6000', 'p(99)<12000'],
      }
    : {
        http_req_failed: ['rate==0'],
        me_duration: ['p(95)<3000', 'p(99)<6000'],
        schedule_duration: ['p(95)<4000', 'p(99)<8000'],
      },
};

function extractCookie(res, name) {
  if (res.cookies && res.cookies[name] && res.cookies[name].length > 0) {
    return res.cookies[name][0].value;
  }
  const rawHeader = res.headers['Set-Cookie'] || '';
  const re = new RegExp(`${name}=([^;]+)`);
  const m = re.exec(rawHeader);
  return m ? m[1] : '';
}

export function setup() {
  const suffix = `${Date.now()}${Math.floor(Math.random() * 1000)}`;
  const login = __ENV.EXISTING_LOGIN || `k6_${suffix}`;
  const password = __ENV.EXISTING_PASSWORD || 'SuperSecret123!';
  const email = `${login}@example.com`;
  const csrf = `k6csrf${suffix}`;
  const baseHeaders = {
    'Content-Type': 'application/json',
    Origin: ORIGIN,
    'X-CSRF-Token': csrf,
    Cookie: `tf_csrf=${csrf}`,
  };

  if (!__ENV.EXISTING_LOGIN) {
    const reg = http.post(
      `${BASE}/api/v1/auth/register`,
      JSON.stringify({ email, login, password }),
      { headers: baseHeaders },
    );
    if (reg.status !== 201) {
      throw new Error(`register failed: ${reg.status} ${reg.body}`);
    }
  }

  const loginRes = http.post(
    `${BASE}/api/v1/auth/login`,
    JSON.stringify({ login, password }),
    { headers: baseHeaders },
  );
  if (loginRes.status !== 200) {
    throw new Error(`login failed: ${loginRes.status} ${loginRes.body}`);
  }

  const sid = extractCookie(loginRes, '__Host-tf_sid');
  const nextCsrf = extractCookie(loginRes, 'tf_csrf') || csrf;
  if (!sid) {
    throw new Error('session cookie not found');
  }

  const tripHeaders = {
    'Content-Type': 'application/json',
    Origin: ORIGIN,
    'X-CSRF-Token': nextCsrf,
    Cookie: `__Host-tf_sid=${sid}; tf_csrf=${nextCsrf}`,
  };
  const trip = http.post(
    `${BASE}/api/v1/trips`,
    JSON.stringify({
      title: `Нагрузочный прогон ${suffix}`,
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

  return { sid, csrf: nextCsrf, tripId };
}

export default function (data) {
  const auth = { Cookie: `__Host-tf_sid=${data.sid}; tf_csrf=${data.csrf}` };

  const live = http.get(`${BASE}/health/live`, { headers: auth });
  check(live, { 'health/live = 200': (r) => r.status === 200 });

  if (INCLUDE_STATIC) {
    const ready = http.get(`${BASE}/health/ready`, { headers: auth });
    check(ready, { 'health/ready = 200': (r) => r.status === 200 });
    const home = http.get(`${BASE}/`, { headers: auth });
    check(home, { 'GET / = 200': (r) => r.status === 200 });
  }

  const me = http.get(`${BASE}/api/v1/me`, { headers: auth });
  meTrend.add(me.timings.duration);
  check(me, { 'GET /me = 200': (r) => r.status === 200 });

  const trips = http.get(`${BASE}/api/v1/trips?page=1`, { headers: auth });
  scheduleTrend.add(trips.timings.duration);
  check(trips, { 'GET /trips = 200': (r) => r.status === 200 });

  const day = http.get(`${BASE}/api/v1/trips/${data.tripId}/days/2026-05-15`, {
    headers: auth,
  });
  scheduleTrend.add(day.timings.duration);
  check(day, { 'GET /days/:date = 200': (r) => r.status === 200 });

  if (DO_MUTATE) {
    const mutHeaders = {
      'Content-Type': 'application/json',
      Origin: ORIGIN,
      'X-CSRF-Token': data.csrf,
      Cookie: `__Host-tf_sid=${data.sid}; tf_csrf=${data.csrf}`,
    };
    const pName = `Место_${__VU}_${__ITER}`;
    const created = http.post(
      `${BASE}/api/v1/trips/${data.tripId}/places`,
      JSON.stringify({ name: pName, lat: 41.8902, lon: 12.4922 }),
      { headers: mutHeaders },
    );
    mutationTrend.add(created.timings.duration);
    check(created, { 'POST /places = 201': (r) => r.status === 201 });
    if (created.status === 201) {
      const createdId = JSON.parse(created.body).id;
      const listAfter = http.get(`${BASE}/api/v1/trips/${data.tripId}/places`, { headers: auth });
      check(listAfter, {
        'created place persisted': (r) => r.status === 200 && r.body.indexOf(createdId) !== -1,
      });
      const del = http.del(`${BASE}/api/v1/trips/${data.tripId}/places/${createdId}`, null, {
        headers: mutHeaders,
      });
      mutationTrend.add(del.timings.duration);
      check(del, { 'DELETE /places = 204': (r) => r.status === 204 });
    }
  }

  if (SLEEP_SECONDS > 0) {
    sleep(SLEEP_SECONDS);
  }
}

export function teardown(data) {
  const mutHeaders = {
    Origin: ORIGIN,
    'X-CSRF-Token': data.csrf,
    Cookie: `__Host-tf_sid=${data.sid}; tf_csrf=${data.csrf}`,
  };
  http.del(`${BASE}/api/v1/trips/${data.tripId}`, null, { headers: mutHeaders });
}
