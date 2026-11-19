import { test, expect } from '@playwright/test';
import { mockCatalog } from './fixtures';

const headers = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': 'content-type', 'Access-Control-Allow-Methods': 'POST, OPTIONS' };

test('forgot password is reachable from sign in and sends the email without a token', async ({ page }) => {
  await mockCatalog(page);
  let submitted: unknown;
  await page.route('**/auth/forgot-password/', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    submitted = route.request().postDataJSON();
    expect(route.request().headers().authorization).toBeUndefined();
    return route.fulfill({ json: { message: 'If an eligible account uses that email, a password reset link will be sent.' }, headers });
  });
  await page.goto('/profile');
  await page.getByRole('link', { name: 'Forgot password?' }).click();
  await expect(page.getByRole('heading', { name: 'Forgot your password?' })).toBeVisible();
  await page.getByLabel('Email address', { exact: true }).fill('creator@example.test');
  await page.screenshot({ path: test.info().outputPath('forgot-password.png'), fullPage: true });
  await page.getByRole('button', { name: 'Send reset link' }).click();
  await expect(page.getByRole('status')).toContainText('If an eligible account');
  expect(submitted).toEqual({ email: 'creator@example.test' });
  await page.getByRole('link', { name: 'Back to sign in' }).click();
  await expect(page.getByRole('button', { name: 'Sign in', exact: true }).first()).toBeVisible();
});

test('reset confirms passwords, handles server validation, clears the link and signs out', async ({ page }) => {
  await mockCatalog(page);
  await page.addInitScript(() => {
    localStorage.setItem('underground_token', 'old-token');
    localStorage.setItem('underground_user', JSON.stringify({ id: 7, displayName: 'Listener', profileType: 'listener' }));
  });
  let attempts = 0;
  await page.route('**/auth/reset-password/', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    attempts++;
    expect(route.request().postDataJSON()).toEqual({ uid: 'Nw', token: 'one-time-token', password: 'FreshPassphrase!937', confirmPassword: 'FreshPassphrase!937' });
    return attempts === 1
      ? route.fulfill({ status: 400, json: { error: 'Please choose a stronger password.' }, headers })
      : route.fulfill({ json: { message: 'Your password has been reset. Sign in with your new password.' }, headers });
  });
  await page.goto('/reset-password#uid=Nw&token=one-time-token');
  await page.getByLabel('New password', { exact: true }).fill('FreshPassphrase!937');
  await page.getByLabel('Confirm new password').fill('DifferentPassphrase!937');
  await page.screenshot({ path: test.info().outputPath('reset-password.png'), fullPage: true });
  await expect(page.getByRole('button', { name: 'Reset password', exact: true })).toBeDisabled();
  await expect(page.getByRole('alert')).toContainText('Passwords must match');
  await page.getByLabel('Confirm new password').fill('FreshPassphrase!937');
  await page.getByRole('button', { name: 'Reset password', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('stronger password');
  await page.getByRole('button', { name: 'Reset password', exact: true }).click();
  await expect(page.getByRole('status')).toContainText('Your password has been reset');
  await expect(page).toHaveURL(/\/reset-password$/);
  expect(await page.evaluate(() => localStorage.getItem('underground_token'))).toBeNull();
  await page.getByRole('link', { name: 'Back to sign in' }).click();
  await expect(page.getByRole('link', { name: 'Forgot password?' })).toBeVisible();
});

test('incomplete and expired links let users request a replacement', async ({ page }) => {
  await mockCatalog(page);
  await page.goto('/reset-password');
  await expect(page.getByRole('alert')).toContainText('incomplete');
  await page.getByRole('link', { name: 'Request a new link' }).click();
  await expect(page.getByLabel('Email address')).toBeVisible();
  await page.route('**/auth/reset-password/', async (route) => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers })
    : route.fulfill({ status: 400, json: { error: 'This password reset link is invalid or has expired. Request a new link.' }, headers }));
  await page.goto('/reset-password#uid=Nw&token=expired');
  await page.getByLabel('New password', { exact: true }).fill('FreshPassphrase!937');
  await page.getByLabel('Confirm new password').fill('FreshPassphrase!937');
  await page.getByRole('button', { name: 'Reset password', exact: true }).click();
  await expect(page.getByRole('alert')).toContainText('expired');
  await expect(page.getByRole('link', { name: 'Request a new link' })).toBeVisible();
});

test('email failures and throttling remain retryable', async ({ page }) => {
  await mockCatalog(page);
  let attempts = 0;
  await page.route('**/auth/forgot-password/', async (route) => {
    if (route.request().method() === 'OPTIONS') return route.fulfill({ status: 204, headers });
    if (++attempts === 1) return route.abort('failed');
    return route.fulfill({ status: 429, json: { error: 'Too many attempts. Please try again in 10 minutes.' }, headers });
  });
  await page.goto('/forgot-password');
  await page.getByLabel('Email address').fill('creator@example.test');
  await page.getByRole('button', { name: 'Send reset link' }).click();
  await expect(page.getByRole('alert')).toBeVisible();
  await expect(page.getByRole('button', { name: 'Send reset link' })).toBeEnabled();
  await page.getByRole('button', { name: 'Send reset link' }).click();
  await expect(page.getByRole('alert')).toContainText('Too many attempts');
});

test('an older server returning an HTML error shows a usable recovery message', async ({ page }) => {
  await page.route('**/auth/forgot-password/', async (route) => route.request().method() === 'OPTIONS'
    ? route.fulfill({ status: 204, headers })
    : route.fulfill({ status: 404, contentType: 'text/html', body: '<h1>Not found</h1>', headers }));
  await page.goto('/forgot-password');
  await page.getByLabel('Email address').fill('creator@example.test');
  await page.getByRole('button', { name: 'Send reset link' }).click();
  await expect(page.getByRole('alert')).toContainText('temporarily unavailable');
  await expect(page.getByRole('button', { name: 'Send reset link' })).toBeEnabled();
});
