import { test, expect } from '@playwright/test';
import { mockCatalog } from './fixtures';

for (const role of ['listener', 'creator'] as const) {
  test(`${role}: new account has an animated role guide, persists until dismissed, then stays dismissed`, async ({ page }) => {
    await mockCatalog(page);
    const user = { id: 91, username: 'newperson', email: 'new@example.test', displayName: 'New Person', profileType: role, bio: '', location: '', disciplines: [], avatar: '' };
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
    await page.route('**/auth/sign-up/', (route) => route.request().method() === 'OPTIONS'
      ? route.fulfill({ status: 204, headers }) : route.fulfill({ json: { token: 'new-token', user, showOnboarding: true }, headers }));
    await page.goto('/profile');
    await page.getByRole('button', { name: 'Create account', exact: true }).first().click();
    await page.getByLabel('Display name', { exact: true }).fill('New Person');
    await page.getByLabel('Username', { exact: true }).fill('newperson');
    await page.getByLabel('Email address', { exact: true }).fill('new@example.test');
    await page.getByLabel('Password', { exact: true }).fill('NewPassphrase!476');
    await page.getByLabel('Confirm password', { exact: true }).fill('NewPassphrase!476');
    await page.getByLabel('Account type').selectOption(role);
    await page.getByRole('button', { name: 'Create account', exact: true }).last().click();
    const guide = page.getByRole('dialog');
    await expect(guide).toBeVisible();
    await expect(guide).toContainText(role === 'creator' ? 'YOUR CREATOR GUIDE' : 'YOUR UNDERGROUND GUIDE');
    expect(await guide.evaluate((element) => getComputedStyle(element).animationName)).toContain('onboarding-arrive');
    await guide.getByRole('button', { name: 'Next', exact: true }).click();
    if (role === 'creator') {
      await expect(guide).toContainText('Make your first release');
      await guide.getByRole('button', { name: 'Next', exact: true }).click();
      await expect(guide).toContainText('Sunset Breeze');
      await expect(guide).toContainText('originality review');
    } else {
      await expect(guide).toContainText('Be part of the conversation');
      await expect(guide).not.toContainText('Make your first release');
    }
    await page.screenshot({ path: test.info().outputPath(`${role}-guide.png`), fullPage: true });
    expect(await guide.evaluate((element) => { const rect = element.getBoundingClientRect(); return rect.left >= 0 && rect.right <= innerWidth && rect.top >= 0 && rect.bottom <= innerHeight; })).toBeTruthy();
    await page.reload();
    await expect(guide).toBeVisible();
    await guide.getByRole('button', { name: 'Close welcome guide' }).click();
    await expect(guide).toHaveCount(0);
    await page.reload();
    await expect(guide).toHaveCount(0);
  });
}

test('existing account login does not launch a creation guide', async ({ page }) => {
  await mockCatalog(page);
  const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };
  await page.route('**/auth/sign-in/', (route) => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers }) : route.fulfill({ json: { token: 'existing-token', showOnboarding: false, user: { id: 7, displayName: 'Returning listener', profileType: 'listener' } }, headers }));
  await page.goto('/profile');
  await page.getByLabel('Username or email').fill('existing');
  await page.getByLabel('Password', { exact: true }).fill('Password123');
  await page.getByRole('button', { name: 'Sign in', exact: true }).last().click();
  await expect(page.getByText('Returning listener').first()).toBeVisible();
  await expect(page.getByRole('dialog')).toHaveCount(0);
});

test('guide respects reduced motion and Escape dismissal', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.addInitScript(() => {
    const user = { id: 14, displayName: 'New Listener', profileType: 'listener' };
    localStorage.setItem('underground_user', JSON.stringify(user));
    localStorage.setItem('underground_token', 'new-token');
    localStorage.setItem('underground_onboarding_pending', JSON.stringify({ id: 14, profileType: 'listener' }));
  });
  await page.goto('/profile');
  const guide = page.getByRole('dialog');
  await expect(guide).toBeVisible();
  expect(await guide.evaluate((element) => getComputedStyle(element).animationName)).toBe('none');
  await page.keyboard.press('Escape');
  await expect(guide).toHaveCount(0);
});
