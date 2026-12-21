import { chromium } from 'playwright';

const BASE = process.env.PERF_BASE_URL || 'http://localhost:18083';
const SOAK_MS = Number(process.env.PERF_SOAK_MS || '600000');
const FPS_MS = Number(process.env.PERF_FPS_MS || '30000');

function buildActivities() {
  const items = [];
  for (let i = 0; i < 100; i++) {
    const row = Math.floor(i / 10);
    const col = i % 10;
    const hour = String(8 + Math.floor(i / 10)).padStart(2, '0');
    const min = String((i % 6) * 10).padStart(2, '0');
    items.push({
      id: `00000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
      placeId: `10000000-0000-4000-8000-${String(i + 1).padStart(12, '0')}`,
      origin: i % 3 === 0 ? 'custom' : 'poi',
      placeName: `Точка маршрута #${i + 1}`,
      address: `Via Roma ${i + 1}`,
      lat: 41.882 + row * 0.0028,
      lon: 12.465 + col * 0.0042,
      visitTime: `${hour}:${min}`,
      sortOrder: i + 1,
      isOutsideCity: false,
    });
  }
  return items;
}

function buildPois() {
  const items = [];
  for (let i = 0; i < 200; i++) {
    const row = Math.floor(i / 20);
    const col = i % 20;
    items.push({
      osmId: `node/${500000 + i}`,
      name: `POI Рим #${i + 1}`,
      lat: 41.88 + row * 0.0025,
      lon: 12.46 + col * 0.0025,
      address: `Piazza #${i + 1}`,
      isOutsideCity: false,
      poiToken: `tok_perf_${i}`,
    });
  }
  return items;
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    args: [
      '--headless=new',
      '--use-gl=angle',
      '--use-angle=d3d11',
      '--enable-webgl',
      '--enable-precise-memory-info',
    ],
  });
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  await cdp.send('Performance.enable');

  const activities = buildActivities();
  const pois = buildPois();
  const suffix = Date.now().toString(36);
  const login = `perf_${suffix}`;

  await page.route('**/api/v1/geo/cities**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [{ name: 'Rome, Italy', lat: 41.8902, lon: 12.4922 }] }),
    }),
  );

  await page.goto(BASE);
  await page.getByRole('tab', { name: 'Регистрация' }).click();
  await page.getByLabel('Логин').fill(login);
  await page.getByLabel('Email').fill(`${login}@example.com`);
  await page.getByLabel('Пароль', { exact: true }).fill('SuperSecret123!');
  await page.getByRole('button', { name: 'Создать аккаунт' }).click();

  await page.getByRole('button', { name: 'Новая поездка' }).click();
  const dialog = page.getByRole('dialog');
  await dialog.getByLabel('Название поездки').fill(`Нагрузка ${suffix}`);
  await dialog.getByLabel('Город назначения').fill('Rome');
  await dialog.getByRole('option', { name: 'Rome, Italy' }).click();
  await dialog.getByLabel('Дата начала').fill('2026-05-15');
  await dialog.getByLabel('Дата окончания').fill('2026-05-18');
  await dialog.getByRole('button', { name: 'Создать поездку' }).click();

  await page.route('**/api/v1/trips/*/days/*', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        dayDate: '2026-05-15',
        dayVersion: 1,
        activities,
      }),
    }),
  );
  await page.route('**/api/v1/trips/*/pois**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: pois }),
    }),
  );

  await page.getByRole('button', { name: 'День 2' }).click();
  await page.getByRole('button', { name: 'День 1' }).click();
  await page.waitForSelector('.activity');

  await page.getByRole('button', { name: 'Каталог' }).click();
  const drawer = page.getByRole('dialog', { name: 'Каталог мест' });
  await drawer.getByRole('tab', { name: 'Поиск по карте' }).click();
  await drawer.getByRole('button', { name: 'Искать на карте' }).click();
  await drawer.getByText('POI Рим #1', { exact: true }).waitFor();

  await page.evaluate(() => {
    window.__perfFrames = [];
    window.__longTasks = [];
    window.__perfActive = true;
    let last = performance.now();
    const tick = (now) => {
      window.__perfFrames.push(now - last);
      last = now;
      if (window.__perfActive) {
        requestAnimationFrame(tick);
      }
    };
    requestAnimationFrame(tick);
    if (typeof PerformanceObserver !== 'undefined') {
      const obs = new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
          window.__longTasks.push(entry.duration);
        }
      });
      try {
        obs.observe({ type: 'longtask' });
      } catch {}
    }
  });

  const cx = 600;
  const cy = 400;

  const fpsStart = Date.now();
  while (Date.now() - fpsStart < FPS_MS) {
    await page.mouse.move(cx, cy);
    await page.mouse.wheel(0, -180);
    await page.mouse.down();
    await page.mouse.move(cx + 90, cy + 50, { steps: 6 });
    await page.mouse.up();
    await page.mouse.wheel(0, 180);
    await page.waitForTimeout(80);
  }

  const fpsReport = await page.evaluate(() => {
    window.__perfActive = false;
    const frames = window.__perfFrames.slice(1);
    const totalMs = frames.reduce((a, b) => a + b, 0);
    const sorted = [...frames].sort((a, b) => a - b);
    const p95 = sorted[Math.floor(sorted.length * 0.95)] || 0;
    const fast = frames.filter((f) => f <= 50).length;
    const maxLongTask = window.__longTasks.length > 0 ? Math.max(...window.__longTasks) : 0;
    return {
      frameCount: frames.length,
      avgFps: totalMs > 0 ? Number(((frames.length * 1000) / totalMs).toFixed(2)) : 0,
      p95FrameMs: Number(p95.toFixed(2)),
      pctFastFrames: frames.length > 0 ? Number(((fast / frames.length) * 100).toFixed(2)) : 0,
      maxLongTaskMs: Number(maxLongTask.toFixed(2)),
    };
  });
  console.log('FPS_PHASE', JSON.stringify(fpsReport));

  const soakStart = Date.now();
  let step = 0;
  while (Date.now() - soakStart < SOAK_MS) {
    step += 1;
    await page.mouse.move(cx, cy);
    await page.mouse.wheel(0, step % 2 === 0 ? -150 : 150);
    await page.mouse.down();
    await page.mouse.move(cx + (step % 2 === 0 ? 40 : -40), cy + 25, { steps: 4 });
    await page.mouse.up();
    await page.waitForTimeout(350);
  }

  await cdp.send('HeapProfiler.collectGarbage');
  const heapMiB = await page.evaluate(() => {
    const mem = performance.memory;
    return mem ? Number((mem.usedJSHeapSize / (1024 * 1024)).toFixed(2)) : -1;
  });
  const metrics = await cdp.send('Performance.getMetrics');
  const cdpHeap = metrics.metrics.find((m) => m.name === 'JSHeapUsedSize');
  const cdpHeapMiB = cdpHeap ? Number((cdpHeap.value / (1024 * 1024)).toFixed(2)) : -1;

  console.log(
    'MEMORY_PHASE',
    JSON.stringify({
      soakMinutes: Number((SOAK_MS / 60000).toFixed(2)),
      usedJSHeapMiB: heapMiB,
      cdpJSHeapMiB: cdpHeapMiB,
      within400MiB: Math.max(heapMiB, cdpHeapMiB) <= 400,
    }),
  );

  await browser.close();

  if (fpsReport.avgFps < 30 || fpsReport.pctFastFrames < 95 || fpsReport.maxLongTaskMs > 200) {
    process.exitCode = 1;
  }
  if (Math.max(heapMiB, cdpHeapMiB) > 400 || Math.max(heapMiB, cdpHeapMiB) < 0) {
    process.exitCode = 1;
  }
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
