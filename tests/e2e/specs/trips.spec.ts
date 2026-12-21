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
