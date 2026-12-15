import { expect, test } from '@playwright/test';

import { createTrip, mockGeo, register, uniqueEmail, uniqueLogin, uniqueSuffix } from './helpers';

test('E2E-COL-01: приглашение по логину и принятие редактором (С-2/С-3, ФТ-18..ФТ-27)', async ({
  browser,
}) => {
  const ownerLogin = uniqueLogin('owner');
  const inviteeLogin = uniqueLogin('editor');

  const editorContext = await browser.newContext();
  const editor = await editorContext.newPage();
  await register(editor, inviteeLogin, uniqueEmail(inviteeLogin));
  await expect(editor.getByText(inviteeLogin)).toBeVisible();

  const ownerContext = await browser.newContext();
  const owner = await ownerContext.newPage();
  await mockGeo(owner);
  await register(owner, ownerLogin, uniqueEmail(ownerLogin));
  await expect(owner.getByText(ownerLogin)).toBeVisible();

  const title = `Поездка ${uniqueSuffix()}`;
  await createTrip(owner, title);
  await expect(owner.getByRole('button', { name: title })).toBeVisible();

  await owner.getByRole('button', { name: 'Пригласить' }).click();
  const dialog = owner.getByRole('dialog');
  await dialog.getByLabel('Логин пользователя').fill(inviteeLogin);
  await dialog.getByRole('button', { name: 'Пригласить' }).click();
  await expect(dialog.getByText(inviteeLogin)).toBeVisible();

  await editor.getByRole('button', { name: /Приглашения/ }).click();
  await expect(editor.getByText(`«${title}»`)).toBeVisible();
  await expect(editor.getByText(/Осталось \d+ дней из 30 \(БП-3\)/)).toBeVisible();
  await editor.getByRole('button', { name: 'Принять' }).click();

  await editor.getByRole('button', { name: 'Мои поездки' }).click();
  await expect(editor.getByRole('heading', { name: title })).toBeVisible();
  await expect(editor.getByText('Редактор')).toBeVisible();

  await ownerContext.close();
  await editorContext.close();
});
