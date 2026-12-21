import { expect, test } from '@playwright/test';

import { createTrip, mockGeo, register, uniqueEmail, uniqueLogin, uniqueSuffix } from './helpers';

test('E2E-TRIP-01: создание поездки, список и карточка (С-1.2–С-1.4, ФТ-9..ФТ-13)', async ({
  page,
}) => {
  const login = uniqueLogin('owner');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));
  await expect(page.getByText(login)).toBeVisible();
  await expect(page.getByText('У вас пока нет поездок')).toBeVisible();

  const title = `Поездка ${uniqueSuffix()}`;
  await createTrip(page, title);

  await expect(page.getByRole('button', { name: title })).toBeVisible();
  await expect(page.getByRole('button', { name: /15 мая/ })).toBeVisible();
  await expect(page.getByRole('button', { name: /18 мая/ })).toBeVisible();

  await page.getByRole('button', { name: 'К поездкам' }).click();
  await expect(page.getByRole('heading', { name: title })).toBeVisible();
  await expect(page.getByText('Rome, Italy')).toBeVisible();
  await expect(page.getByText(/15–18 мая 2026 · 4 дня/)).toBeVisible();
});

test('E2E-TRIP-02: поиск по названию, пустой результат, очистка и открытие поездки', async ({
  page,
}) => {
  const login = uniqueLogin('search');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));

  const romeTitle = `Римские каникулы ${uniqueSuffix()}`;
  await createTrip(page, romeTitle);
  await page.getByRole('button', { name: 'К поездкам' }).click();

  const search = page.getByLabel('Поиск по названию');
  await search.fill('рим');
  await expect(page.getByRole('heading', { name: romeTitle })).toBeVisible();
  await expect(page.locator('article')).toHaveCount(1);

  await search.fill('Нет такой поездки');
  await expect(page.getByText('По запросу ничего не найдено')).toBeVisible();
  await expect(page.getByText('У вас пока нет поездок')).toHaveCount(0);
  await expect(page.getByRole('button', { name: 'Создать поездку', exact: true })).toHaveCount(0);

  await search.fill('');
  await expect(page.getByRole('heading', { name: romeTitle })).toBeVisible();

  await search.fill('рим');
  const resultCard = page.locator('article').filter({ hasText: romeTitle });
  await resultCard.getByRole('button', { name: 'Открыть поездку' }).click();
  await expect(page.getByRole('button', { name: romeTitle })).toBeVisible();
});

test('E2E-TRIP-03: ошибка поиска, повтор и игнорирование устаревшего ответа', async ({
  page,
}) => {
  const login = uniqueLogin('race');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));

  const romeTitle = `Римские каникулы ${uniqueSuffix()}`;
  const vacationTitle = `Отпуск в горах ${uniqueSuffix()}`;
  await createTrip(page, romeTitle);
  await page.getByRole('button', { name: 'К поездкам' }).click();
  await createTrip(page, vacationTitle);
  await page.getByRole('button', { name: 'К поездкам' }).click();

  await page.route('**/api/v1/trips?*q=*', async (route) => {
    const url = new URL(route.request().url());
    if (url.searchParams.get('q') === 'Рим') {
      await new Promise((resolve) => setTimeout(resolve, 700));
    }
    await route.continue();
  });

  await page.setViewportSize({ width: 360, height: 800 });
  const search = page.getByLabel('Поиск по названию');
  const searchWrapper = search.locator('..');
  const searchBox = await searchWrapper.boundingBox();
  expect(searchBox).not.toBeNull();
  expect(searchBox!.height).toBeGreaterThanOrEqual(44);
  const inactiveBorder = await searchWrapper.evaluate((element) => getComputedStyle(element).borderColor);
  await search.focus();
  await expect(search).toBeFocused();
  const activeBorder = await searchWrapper.evaluate((element) => getComputedStyle(element).borderColor);
  expect(activeBorder).not.toBe(inactiveBorder);
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);

  await search.fill('Рим');
  await page.waitForTimeout(350);
  await expect(page.locator('.trip-skeleton').first()).toBeVisible();
  await search.fill('Отпуск');
  await expect(page.getByRole('heading', { name: vacationTitle })).toBeVisible();
  await expect(page.getByRole('heading', { name: romeTitle })).toHaveCount(0);
  await page.waitForTimeout(800);
  await expect(page.getByRole('heading', { name: vacationTitle })).toBeVisible();
  await expect(page.getByRole('heading', { name: romeTitle })).toHaveCount(0);
  await page.unroute('**/api/v1/trips?*q=*');

  await page.route('**/api/v1/trips?*q=Ошибка*', (route) => route.abort('failed'));
  await search.fill('Ошибка');
  await expect(page.getByText('Не удалось загрузить список поездок')).toBeVisible();
  await expect(page.getByText('По запросу ничего не найдено')).toHaveCount(0);
  await page.unroute('**/api/v1/trips?*q=Ошибка*');
  await page.getByRole('button', { name: 'Повторить попытку' }).click();
  await expect(page.getByText('По запросу ничего не найдено')).toBeVisible();

  await search.focus();
  await page.keyboard.press('Control+A');
  await page.keyboard.press('Backspace');
  await expect(page.getByRole('heading', { name: romeTitle })).toBeVisible();
  await expect(page.getByRole('heading', { name: vacationTitle })).toBeVisible();
  await page.keyboard.type('Отпуск');
  await expect(page.getByRole('heading', { name: vacationTitle })).toBeVisible();
  await expect(page.getByRole('heading', { name: romeTitle })).toHaveCount(0);
  const openResult = page.getByRole('button', { name: 'Открыть поездку' });
  await openResult.focus();
  await page.keyboard.press('Enter');
  await expect(page.getByText(vacationTitle, { exact: true })).toBeVisible();
});
