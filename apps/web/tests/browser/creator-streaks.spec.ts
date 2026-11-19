import { test, expect } from '@playwright/test';
import { mockCatalog } from './fixtures';

test('creator calendar shows both streaks, Sunset Breeze, and pending milestones', async ({ page }, info) => {
  await mockCatalog(page);
  await page.addInitScript(() => {
    localStorage.setItem('underground_theme', 'abyssinia');
    localStorage.setItem('underground_token', 'creator-token');
    localStorage.setItem('underground_user', JSON.stringify({ id: 42, displayName: 'Creator', profileType: 'creator' }));
  });
  const methods: string[] = [];
  const months: (string | null)[] = [];
  await page.clock.install({ time: new Date('2035-03-07T12:00:00Z') });
  await page.route('**/creator/streaks/**', async (route) => {
    const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'authorization', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS' };
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    methods.push(route.request().method());
    const requestedMonth = new URL(route.request().url()).searchParams.get('month');
    months.push(requestedMonth);
    return route.fulfill({ headers, json: { today: '2026-11-19', month: requestedMonth || '2026-11', loginStreak: 15, uploadStreak: 15, bonuses: [], summaries: { login: { current: 15, best: 15, progress: 0, daysToNext: 15, freezes: 0, frozenDates: [], rewardEtb: 300 }, upload: { current: 15, best: 15, progress: 0, daysToNext: 15, freezes: 0, frozenDates: [], rewardEtb: 600 } }, week: [],
      days: [{ date: '2026-11-17', login: true, upload: false }, { date: '2026-11-18', login: false, upload: true }, { date: '2026-11-19', login: true, upload: true }],
      milestones: ['login', 'upload'].map((kind) => ({ kind, startDate: '2026-11-05', endDate: '2026-11-19', amountEtb: kind === 'login' ? 300 : 600, status: 'pending' })) } });
  });
  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Your creative rhythm' })).toBeVisible();
  await page.getByRole('button', { name: 'Open login streak details' }).click();
  await page.getByText('Monthly activity', { exact: true }).click();
  await expect(page.getByRole('heading', { name: 'November 2026' })).toBeVisible();
  await expect(page.locator('.calendar-day.is-today time')).toHaveAttribute('datetime', '2026-11-19');
  expect(months[0]).toBeNull();
  await expect(page.locator('.calendar-day.both .streak-flame--both')).toHaveCount(1);
  await expect(page.locator('.calendar-day.login .streak-flame--login')).toHaveCount(1);
  await expect(page.locator('.calendar-day.upload .streak-flame--upload')).toHaveCount(1);
  await expect(page.locator('.calendar-day.both')).toHaveAttribute('aria-label', '2026-11-19: Sunset Breeze: login and upload');
  await expect(page.locator('.calendar-day.login')).toHaveCount(1);
  await expect(page.locator('.calendar-day.upload')).toHaveCount(1);
  await expect(page.locator('.streak-milestones')).toContainText('Sunset Breeze · 900 ETB');
  await expect(page.locator('.streak-milestones')).toContainText('Pending originality review');
  await expect(page.getByRole('combobox', { name: 'Color theme' })).toHaveValue('light');
  await expect(page.getByRole('option', { name: 'Abyssinia' })).toHaveCount(0);
  expect(methods[0]).toBe('POST');
  await page.clock.setFixedTime(new Date('1998-01-01T12:00:00Z'));
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect(page.getByRole('heading', { name: 'November 2026' })).toBeVisible();
  await page.screenshot({ path: test.info().outputPath('creator-calendar.png'), fullPage: true });
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBeTruthy();
  await page.getByRole('button', { name: 'Previous month' }).click();
  await expect(page.getByRole('heading', { name: 'October 2026' })).toBeVisible();
  expect(methods).toContain('GET');
});

test('welcome screen remains during initial load and dismisses on error; listeners have no calendar', async ({ page }) => {
  let release: () => void = () => {};
  const gate = new Promise<void>((done) => { release = done; });
  await page.route('**/graphql/', async (route) => { await gate; await route.fulfill({ status: 503, json: { error: 'Unavailable' }, headers: { 'Access-Control-Allow-Origin': '*' } }); });
  await page.goto('/');
  await expect(page.getByText('Welcome to Ethio Underground')).toBeVisible();
  release();
  await expect(page.getByText('Welcome to Ethio Underground')).toHaveCount(0);
  await expect(page.getByRole('heading', { name: 'Could not load the catalog' })).toBeVisible();
  await expect(page.locator('.creator-calendar')).toHaveCount(0);
});

test('post play comment and share controls align and comment opens the conversation', async ({ page }) => {
  await mockCatalog(page);
  await page.route('**/works/1/comments/**', (route) => route.fulfill({ json: { comments: [], page: 1, total: 0, hasMore: false }, headers: { 'Access-Control-Allow-Origin': '*' } }));
  await page.goto('/');
  const actions = page.locator('[data-work-id="1"] .work-actions');
  const play = await actions.getByRole('button', { name: 'Play Midnight in Addis' }).boundingBox();
  const comment = await actions.getByRole('link', { name: 'Comment on Midnight in Addis' }).boundingBox();
  const share = await actions.getByRole('button', { name: 'Share Midnight in Addis' }).boundingBox();
  expect(Math.abs(play!.y - comment!.y)).toBeLessThan(2);
  expect(Math.abs(play!.y - share!.y)).toBeLessThan(2);
  await actions.getByRole('link', { name: 'Comment on Midnight in Addis' }).click();
  await expect(page.getByRole('heading', { name: 'Conversation' })).toBeVisible();
  await expect(page).toHaveURL(/#comments$/);
});
