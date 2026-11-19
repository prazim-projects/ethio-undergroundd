import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { mockCatalog, mockCreatorRewards } from './fixtures';

test('reference-style streak popup, freeze balance, league cards and rules work together', async ({ page }, info) => {
  await mockCatalog(page); await mockCreatorRewards(page);
  await page.addInitScript(() => {
    localStorage.setItem('underground_token', 'creator-token');
    localStorage.setItem('underground_user', JSON.stringify({ id: 42, username: 'audit', displayName: 'Creator', profileType: 'creator' }));
  });
  await page.goto('/');
  const opener = page.getByRole('button', { name: 'Open login streak details' });
  await expect(opener).toContainText('300 ETB');
  await expect(page.locator('.streak-mini-stats')).toContainText('1 freezes');
  await expect(page.locator('.leaderboard-card')).toContainText('+500 ETB each');
  await page.screenshot({ path: test.info().outputPath('engagement-cards.png'), fullPage: true });
  await opener.click();
  const dialog = page.getByRole('dialog', { name: 'Your login streak' });
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText('Your fire is still growing');
  await expect(dialog).toContainText('Sunset Breeze · 900 ETB');
  await expect(dialog).toContainText('Pending originality review');
  await page.screenshot({ path: test.info().outputPath('fire-popup.png'), fullPage: true });
  await page.keyboard.press('Escape');
  await expect(dialog).toHaveCount(0); await expect(opener).toBeFocused();
  await page.getByRole('button', { name: 'Upload fire', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Open upload streak details' })).toContainText('600 ETB');
  await page.locator('.league-links').getByRole('link', { name: 'Full leaderboard' }).click();
  await expect(page.getByRole('heading', { name: 'The Creator League.' })).toBeVisible();
  await expect(page.locator('.league-list li')).toHaveCount(3);
  await page.locator('.league-links').getByRole('link', { name: 'Rewards & rules' }).click();
  await expect(page.getByRole('heading', { name: 'Your rhythm. Your rewards.' })).toBeVisible();
  await expect(page.locator('.rules-reward-grid')).toContainText('300 ETB');
  await expect(page.locator('.rules-reward-grid')).toContainText('600 ETB');
  await expect(page.locator('.rules-reward-grid')).toContainText('+500 ETB');
  await expect(page.locator('.rewards-rules')).toContainText('1,400 ETB');
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  const audit = await new AxeBuilder({ page }).withTags(['wcag2a', 'wcag2aa']).analyze();
  expect(audit.violations.map((item) => item.id)).toEqual([]);
});

test('countdown uses server duration and monotonic time, ignoring local date changes', async ({ page }) => {
  await mockCatalog(page);
  await page.clock.install({ time: new Date('2040-02-01T00:00:00Z') });
  await page.goto('/leaderboard');
  await expect(page.locator('.league-countdown')).toContainText('10d');
  await page.clock.setFixedTime(new Date('1998-01-01T00:00:00Z'));
  await expect(page.locator('.league-countdown')).toContainText('10d');
  await page.clock.fastForward(2000);
  await expect(page.locator('.league-countdown')).toContainText('9d 23h 59m 58s');
});
