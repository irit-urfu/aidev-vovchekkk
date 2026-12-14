import AxeBuilder from '@axe-core/playwright';
import { expect, test } from '@playwright/test';

import { register, uniqueEmail, uniqueLogin } from './helpers';

test('E2E-A11Y-01: отсутствие горизонтальной прокрутки при 360 CSS px (НФТ-35, UI-1)', async ({
  page,
}) => {
  await page.setViewportSize({ width: 360, height: 720 });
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
});

test('E2E-A11Y-02: axe-core без critical-нарушений на экране входа (НФТ-36)', async ({ page }) => {
  await page.goto('/');
  await expect(page.getByRole('button', { name: 'Войти в TripFlow' })).toBeVisible();

  const results = await new AxeBuilder({ page }).analyze();
  const critical = results.violations.filter((violation) => violation.impact === 'critical');
  expect(critical, JSON.stringify(critical, null, 2)).toHaveLength(0);
});
