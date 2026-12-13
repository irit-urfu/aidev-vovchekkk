import { expect, test } from '@playwright/test';

import { createTrip, mockGeo, register, uniqueEmail, uniqueLogin, uniqueSuffix } from './helpers';

test('E2E-TRIP-01: создание поездки, список и карточка (С-1.2–С-1.4, ФТ-9..ФТ-13)', async ({
  page,
}) => {
  const login = uniqueLogin('owner');
  await mockGeo(page);
  await register(page, login, uniqueEmail(login));
  await expect(page.getByText(login)).toBeVisible();
  await expect(page.getByText('Пока нет поездок. Создайте первую поездку.')).toBeVisible();

  const title = `Поездка ${uniqueSuffix()}`;
  await createTrip(page, title);

  await expect(page.getByRole('heading', { name: title })).toBeVisible();
  await expect(page.getByRole('button', { name: '2026-05-15' })).toBeVisible();
  await expect(page.getByRole('button', { name: '2026-05-18' })).toBeVisible();

  await page.getByRole('button', { name: 'Назад' }).click();
  await expect(page.getByRole('heading', { name: title })).toBeVisible();
  await expect(page.getByText('Rome, Italy · 2026-05-15 — 2026-05-18')).toBeVisible();
});
