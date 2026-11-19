import { test, expect } from '@playwright/test';
import { mockCatalog } from './fixtures';

test('release discussion displays comments and public sharing links', async ({ page }) => {
  await mockCatalog(page);
  await page.route('**/works/1/comments/?page=1', async (route) => {
    await route.fulfill({ json: {
      comments: [{ id: 9, body: '<script>unsafe</script> A great track.', author: 'Listener', createdAt: '2026-01-01T12:00:00Z', isOwn: false }],
      page: 1, total: 1, hasMore: false,
    }, headers: { 'Access-Control-Allow-Origin': '*' } });
  });
  await page.goto('/');
  await page.locator('[data-work-id="1"]').getByRole('link', { name: 'Comment on Midnight in Addis' }).click();
  await expect(page.getByRole('heading', { name: 'Conversation' })).toBeVisible();
  await expect(page.locator('.comment-card')).toContainText('<script>unsafe</script>');
  expect(await page.evaluate(() => (window as any).unsafe)).toBeUndefined();
  await expect(page.getByRole('link', { name: 'Share on Telegram' })).toHaveAttribute('href', /https:\/\/t\.me\/share\/url\?url=/);
  await expect(page.getByRole('link', { name: 'Sign in or create an account' })).toBeVisible();
});

test('signed-in listener can post and remove a comment', async ({ page }) => {
  await mockCatalog(page);
  await page.addInitScript(() => {
    localStorage.setItem('underground_token', 'test-token');
    localStorage.setItem('underground_user', JSON.stringify({ id: 7, username: 'listener', displayName: 'Listener', profileType: 'listener' }));
  });
  let comments: { id: number; body: string; author: string; createdAt: string; isOwn: boolean }[] = [];
  await page.route('**/works/1/comments/**', async (route) => {
    const method = route.request().method();
    const headers = {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET, POST, DELETE, OPTIONS',
      'Access-Control-Allow-Headers': 'authorization, content-type',
    };
    if (method === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (method === 'POST') {
      comments = [{ id: 10, body: route.request().postDataJSON().body, author: 'Listener', createdAt: '2026-01-01T12:00:00Z', isOwn: true }];
      return route.fulfill({ status: 201, json: { comment: comments[0] }, headers });
    }
    if (method === 'DELETE') {
      comments = [];
      return route.fulfill({ json: { deleted: true }, headers });
    }
    return route.fulfill({ json: { comments, page: 1, total: comments.length, hasMore: false }, headers });
  });
  await page.goto('/works/work-1');
  await page.getByLabel('Add your voice').fill('Love this release.');
  await page.getByRole('button', { name: 'Post comment' }).click();
  await expect(page.locator('.comment-card')).toContainText('Love this release.');
  await page.getByRole('button', { name: 'Remove' }).click();
  await expect(page.locator('.comment-card')).toHaveCount(0);
  await expect(page.getByText('No comments yet.')).toBeVisible();
});
