import { expect, test } from '@playwright/test';

import { PASSWORD, register, uniqueEmail, uniqueLogin } from './helpers';

test('E2E-AUTH-01: регистрация, выход и повторный вход (С-1.1, ФТ-1..ФТ-8)', async ({ page }) => {
  const login = uniqueLogin('owner');

  await register(page, login, uniqueEmail(login));
  await expect(page.getByText(login)).toBeVisible();

  await page.getByRole('button', { name: 'Выйти' }).click();
  await expect(page.getByRole('button', { name: 'Войти в TripFlow' })).toBeVisible();

  await page.getByLabel('Логин').fill(login);
  await page.getByLabel('Пароль', { exact: true }).fill(PASSWORD);
  await page.getByRole('button', { name: 'Войти в TripFlow' }).click();
  await expect(page.getByText(login)).toBeVisible();
});
