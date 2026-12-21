import { expect, test } from '@playwright/test';

import { createTrip, mockGeo, register, uniqueEmail, uniqueLogin, uniqueSuffix } from './helpers';

test('E2E-SCH-MAP-01: каталог мест, расписание дня и карта (Э-4..Э-6, ФТ-28..ФТ-49)', async ({
  page,
}) => {
  test.slow();
  const login = uniqueLogin('planner');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));
  await expect(page.getByText(login)).toBeVisible();

  await createTrip(page, `Рим ${uniqueSuffix()}`);
  await expect(page.getByText('На этот день ещё ничего не запланировано')).toBeVisible();

  await page.getByRole('button', { name: 'Каталог' }).click();
  const drawer = page.getByRole('dialog', { name: 'Каталог мест' });
  await expect(drawer).toBeVisible();

  await drawer.getByRole('button', { name: 'Сохранить пользовательское место' }).click();
  await drawer.getByLabel('Название места').fill('Колизей');
  await drawer.getByLabel('Широта').fill('41.8902');
  await drawer.getByLabel('Долгота').fill('12.4922');
  await drawer.getByRole('button', { name: 'Сохранить место' }).click();
  await expect(drawer.getByText('Колизей')).toBeVisible();

  await drawer.getByRole('button', { name: 'Сохранить пользовательское место' }).click();
  await drawer.getByLabel('Название места').fill('Отель Artemis');
  await drawer.getByLabel('Широта').fill('41.9012');
  await drawer.getByLabel('Долгота').fill('12.4956');
  await drawer.getByRole('button', { name: 'Сохранить место' }).click();
  await expect(drawer.getByText('Отель Artemis')).toBeVisible();

  await drawer.getByRole('button', { name: '+ В день' }).first().click();
  await expect(page.getByText('1 / 100 активностей')).toBeVisible();
  await drawer.getByRole('button', { name: '+ В день' }).nth(1).click();
  await expect(page.getByText('2 / 100 активностей')).toBeVisible();

  await drawer.getByRole('button', { name: 'Удалить' }).first().click();
  await expect(drawer.getByText(/Нельзя удалить место, так как оно запланировано/)).toBeVisible();
  await drawer.getByRole('button', { name: 'Закрыть' }).first().click();

  const firstTimeBtn = page.getByRole('button', { name: 'Время' }).first();
  await firstTimeBtn.click();
  const timeDialog = page.getByRole('dialog', { name: 'Время посещения' });
  await expect(timeDialog).toBeVisible();
  await timeDialog.getByRole('group', { name: 'Часы' }).getByRole('button', { name: '14', exact: true }).click();
  await timeDialog.getByRole('group', { name: 'Минуты' }).getByRole('button', { name: '00', exact: true }).click();
  await timeDialog.getByRole('button', { name: 'Применить' }).click();
  await expect(firstTimeBtn).toHaveText('14:00');

  await page.getByRole('button', { name: 'Опустить' }).first().click();
  await expect(page.locator('.activity__name').first()).toHaveText('Отель Artemis');

  await page.getByRole('button', { name: /День 2/ }).click();
  await expect(page.getByText('На этот день ещё ничего не запланировано')).toBeVisible();
  await page.getByRole('button', { name: /День 1/ }).click();
  await expect(page.locator('.activity__name').first()).toHaveText('Отель Artemis');
  await expect(page.getByRole('button', { name: 'Время' }).nth(1)).toHaveText('14:00');

  await page.reload();
  await expect(page.locator('.trip-card').first()).toBeVisible();
  await page.locator('.trip-card').first().getByRole('button', { name: 'Открыть' }).click();
  await expect(page.locator('.activity__name').first()).toHaveText('Отель Artemis');
  await expect(page.getByRole('button', { name: 'Время' }).nth(1)).toHaveText('14:00');

  await page.getByRole('button', { name: 'Каталог' }).click();
  const catalogDialog = page.getByRole('dialog', { name: 'Каталог мест' });
  await catalogDialog.getByRole('tab', { name: 'Поиск по карте' }).click();
  await page.route('**/api/v1/trips/*/pois**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({
        items: [
          {
            osmId: 9001,
            name: 'Fontana di Trevi',
            category: 'attraction',
            lat: 41.9009,
            lon: 12.4833,
            address: 'Piazza di Trevi',
            poiToken: 'tok_trevi_e2e',
          },
        ],
      }),
    }),
  );
  await catalogDialog.getByRole('button', { name: 'Искать на карте' }).click();
  await expect(catalogDialog.getByText('Fontana di Trevi')).toBeVisible();

  await page.route('**/api/v1/trips/*/pois**', (route) =>
    route.fulfill({
      status: 502,
      contentType: 'application/json',
      body: JSON.stringify({
        error: 'OVERPASS_UNAVAILABLE',
        message: 'Overpass timeout',
        requestId: 'req-e2e-502',
      }),
    }),
  );
  await catalogDialog.getByRole('button', { name: 'Искать на карте' }).click();
  await expect(catalogDialog.getByText(/Поиск по карте временно недоступен/)).toBeVisible();
  await catalogDialog.getByRole('button', { name: 'Закрыть' }).first().click();

  await page.route('**/api/v1/trips/*/days/*/activities/reorder', (route) =>
    route.fulfill({
      status: 409,
      contentType: 'application/json',
      body: JSON.stringify({
        error: 'DAY_VERSION_CONFLICT',
        message: 'Version conflict',
        requestId: 'req-e2e-409',
      }),
    }),
  );
  await page.getByRole('button', { name: 'Опустить' }).first().click();
  await expect(page.getByText(/План дня был изменён другим участником/)).toBeVisible();
  await page.unroute('**/api/v1/trips/*/days/*/activities/reorder');

  await expect(page.locator('.marker').nth(1)).toBeVisible();
  await page.waitForTimeout(800);
  const markerBoxBefore = await page.locator('.marker').nth(1).boundingBox();
  const hasMaplibreBefore = await page
    .locator('.marker')
    .nth(1)
    .evaluate((el) => el.classList.contains('maplibregl-marker'));
  await page.locator('.activity').first().click();
  await expect(page.locator('.marker').first()).toHaveClass(/marker--active/);
  await expect(page.locator('.map-preview')).toBeVisible();
  await page.waitForTimeout(200);
  const activeMarkerBox = await page.locator('.marker').first().boundingBox();
  const previewBox = await page.locator('.map-preview').boundingBox();
  expect(activeMarkerBox).not.toBeNull();
  expect(previewBox).not.toBeNull();
  const horizontalGap = Math.max(
    0,
    previewBox!.x - (activeMarkerBox!.x + activeMarkerBox!.width),
    activeMarkerBox!.x - (previewBox!.x + previewBox!.width),
  );
  expect(horizontalGap).toBeLessThanOrEqual(40);
  const markerBoxAfter = await page.locator('.marker').nth(1).boundingBox();
  const hasMaplibreAfter = await page
    .locator('.marker')
    .nth(1)
    .evaluate((el) => el.classList.contains('maplibregl-marker'));
  expect(hasMaplibreAfter).toBe(hasMaplibreBefore);
  expect(markerBoxBefore).not.toBeNull();
  expect(markerBoxAfter).not.toBeNull();
  expect(Math.abs(markerBoxAfter!.x - markerBoxBefore!.x)).toBeLessThanOrEqual(2);
  expect(Math.abs(markerBoxAfter!.y - markerBoxBefore!.y)).toBeLessThanOrEqual(2);
  await page.locator('.activity').first().click();
  await expect(page.locator('.marker').first()).not.toHaveClass(/marker--active/);

  await page.getByRole('button', { name: 'Карта' }).click();
  await expect(page.getByRole('button', { name: 'FitBounds' })).toBeVisible();
  await page.locator('.map-overlay__row').first().click();
  await expect(page.locator('.map-preview')).toBeVisible();
  await page.locator('.map-preview').getByRole('button', { name: 'Удалить' }).click();
  await page.getByRole('button', { name: 'Открыть расписание' }).click();
  await expect(page.getByText('1 / 100 активностей')).toBeVisible();

  await page.getByRole('button', { name: 'Каталог' }).click();
  const reopenDrawer = page.getByRole('dialog', { name: 'Каталог мест' });
  await reopenDrawer.locator('.listrow', { hasText: 'Отель Artemis' }).getByRole('button', { name: 'Удалить' }).click();
  await expect(reopenDrawer.getByText('Сохранённые места · 1')).toBeVisible();
  await reopenDrawer.getByRole('button', { name: 'Закрыть' }).first().click();

  await page.getByRole('button', { name: 'Карта' }).click();
  await page.evaluate(() => window.dispatchEvent(new Event('offline')));
  await expect(page.getByText('Карта временно недоступна')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Повторить загрузку карты' })).toBeVisible();
  await page.evaluate(() => window.dispatchEvent(new Event('online')));
  await expect(page.getByRole('button', { name: 'FitBounds' })).toBeVisible();
  await page.getByRole('button', { name: 'Открыть расписание' }).click();
  await expect(page.getByText('1 / 100 активностей')).toBeVisible();
});
