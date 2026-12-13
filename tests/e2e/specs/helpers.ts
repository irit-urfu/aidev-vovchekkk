import type { Page } from '@playwright/test';

export const PASSWORD = 'SuperSecret123!';

let counter = 0;

export function uniqueSuffix(): string {
  counter += 1;
  return `${Date.now().toString(36)}${counter}`;
}

export function uniqueLogin(prefix: string): string {
  return `${prefix}_${uniqueSuffix()}`.slice(0, 30);
}

export function uniqueEmail(login: string): string {
  return `${login}@example.com`;
}

export async function register(page: Page, login: string, email: string): Promise<void> {
  await page.goto('/');
  await page.getByRole('button', { name: 'Нет учётной записи? Зарегистрируйтесь' }).click();
  await page.getByLabel('Логин').fill(login);
  await page.getByLabel('Email').fill(email);
  await page.getByLabel('Пароль').fill(PASSWORD);
  await page.getByRole('button', { name: 'Зарегистрироваться' }).click();
}

export async function mockGeo(page: Page, name = 'Rome, Italy'): Promise<void> {
  await page.route('**/api/v1/geo/cities**', (route) =>
    route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ items: [{ name, lat: 41.8902, lon: 12.4922 }] }),
    }),
  );
}

export async function createTrip(page: Page, title: string): Promise<void> {
  await page.getByRole('button', { name: 'Новая поездка' }).click();
  await page.getByLabel('Название поездки').fill(title);
  await page.getByLabel('Город').fill('Rome');
  await page.getByRole('button', { name: 'Найти город' }).click();
  await page.getByRole('button', { name: 'Rome, Italy' }).click();
  await page.getByLabel('Дата начала').fill('2026-05-15');
  await page.getByLabel('Дата окончания').fill('2026-05-18');
  await page.getByRole('button', { name: 'Создать' }).click();
}
