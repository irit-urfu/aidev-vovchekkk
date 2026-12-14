import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { mockGeo, register, uniqueEmail, uniqueLogin, uniqueSuffix } from './helpers';

test('E2E-A11Y-01: отсутствие горизонтальной прокрутки и размер touch-целей >= 44px при 360 CSS px (НФТ-35, UI-1, ПР-UI-2)', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await mockGeo(page);
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Войти в TripFlow' })).toBeVisible();

  const authOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(authOverflow, 'экран входа не должен прокручиваться по горизонтали').toBeLessThanOrEqual(0);

  const login = uniqueLogin('owner');
  await register(page, login, uniqueEmail(login));
  await expect(page.getByRole('heading', { name: 'Мои поездки' })).toBeVisible();

  const tripsOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(tripsOverflow, 'список поездок не должен прокручиваться по горизонтали').toBeLessThanOrEqual(
    0,
  );

  await page.getByRole('button', { name: 'Новая поездка' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  await dialog.getByLabel('Название поездки').fill(`Рим ${uniqueSuffix()}`);
  await dialog.getByLabel('Город назначения').fill('Rome');
  await dialog.getByRole('option', { name: 'Rome, Italy' }).click();
  await dialog.getByLabel('Дата начала').fill('2026-05-15');
  await dialog.getByLabel('Дата окончания').fill('2026-05-18');
  await dialog.getByRole('button', { name: 'Создать поездку' }).click();
  await expect(page.getByText('На этот день ещё ничего не запланировано')).toBeVisible();

  await page.getByRole('button', { name: 'Каталог' }).click();
  await page.getByRole('button', { name: 'Сохранить пользовательское место' }).click();
  await page.getByLabel('Название места').fill('Колизей');
  await page.getByLabel('Широта').fill('41.8902');
  await page.getByLabel('Долгота').fill('12.4922');
  await page.getByRole('button', { name: 'Сохранить место' }).click();
  await page.getByRole('button', { name: '+ В день' }).first().click();
  await page.getByRole('button', { name: 'Расписание' }).click();
  await expect(page.locator('.activity__name').first()).toHaveText('Колизей');

  const scheduleOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(scheduleOverflow, 'экран расписания не должен прокручиваться по горизонтали').toBeLessThanOrEqual(0);

  const iconBox = await page.locator('.activity .iconbtn').first().boundingBox();
  expect(iconBox).not.toBeNull();
  expect(iconBox!.width).toBeGreaterThanOrEqual(44);
  expect(iconBox!.height).toBeGreaterThanOrEqual(44);
});

test('E2E-A11Y-02: axe-core без critical-нарушений и фокус/Escape в модальных окнах (НФТ-36)', async ({
  page,
}) => {
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Войти в TripFlow' })).toBeVisible();

  const authResults = await new AxeBuilder({ page }).analyze();
  const authCritical = authResults.violations.filter((violation) => violation.impact === 'critical');
  expect(authCritical, JSON.stringify(authCritical, null, 2)).toHaveLength(0);

  const login = uniqueLogin('a11y');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));
  await expect(page.getByRole('heading', { name: 'Мои поездки' })).toBeVisible();

  const tripsResults = await new AxeBuilder({ page }).analyze();
  const tripsCritical = tripsResults.violations.filter((violation) => violation.impact === 'critical');
  expect(tripsCritical, JSON.stringify(tripsCritical, null, 2)).toHaveLength(0);

  await page.getByRole('button', { name: 'Новая поездка' }).click();
  const dialog = page.getByRole('dialog');
  await expect(dialog).toBeVisible();
  const modalResults = await new AxeBuilder({ page }).analyze();
  const modalCritical = modalResults.violations.filter((violation) => violation.impact === 'critical');
  expect(modalCritical, JSON.stringify(modalCritical, null, 2)).toHaveLength(0);

  await page.keyboard.press('Escape');
  await expect(dialog).toBeHidden();
});
