import { test, expect } from '@playwright/test';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { resolve, sep, extname } from 'node:path';
import { mockCatalog } from './fixtures';

// Serve two genuine generated-worker revisions to test an installed, controlled app.
test('installed PWA discovers an update on resume and activates only after confirmation', async ({ browser }, info) => {
  let version = 1;
  const root = resolve('dist');
  const server = createServer(async (request, response) => {
    try {
      const pathname = new URL(request.url || '/', 'http://localhost').pathname;
      const target = resolve(root, '.' + pathname);
      if (target !== root && !target.startsWith(root + sep)) { response.writeHead(403).end(); return; }
      const extension = extname(target);
      const file = extension ? target : resolve(root, 'index.html');
      let content = await readFile(file);
      if (pathname === '/sw.js') {
        content = Buffer.concat([content, Buffer.from(`\nself.addEventListener('message', e => { if(e.data === 'release-version') e.ports[0].postMessage(${version}); });\n`)]);
      }
      const types: Record<string, string> = { '.js': 'application/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml', '.html': 'text/html', '.webmanifest': 'application/manifest+json' };
      response.writeHead(200, { 'Content-Type': types[extname(file)] || 'application/octet-stream', 'Cache-Control': 'no-store' });
      response.end(content);
    } catch { response.writeHead(404).end(); }
  });
  await new Promise<void>((done) => server.listen(0, '127.0.0.1', done));
  const address = server.address();
  if (!address || typeof address === 'string') throw new Error('Preview address unavailable');
  const origin = `http://127.0.0.1:${address.port}`;
  const context = await browser.newContext({ serviceWorkers: 'allow', viewport: info.project.use.viewport });
  try {
    const page = await context.newPage();
    await mockCatalog(page);
    await page.goto(origin + '/profile');
    await page.evaluate(() => navigator.serviceWorker.ready);
    await page.reload();
    await expect.poll(() => page.evaluate(() => Boolean(navigator.serviceWorker.controller))).toBeTruthy();
    const activeVersion = () => page.evaluate(() => new Promise<number>((done) => {
      const channel = new MessageChannel();
      channel.port1.onmessage = (event) => done(event.data);
      navigator.serviceWorker.controller!.postMessage('release-version', [channel.port2]);
    }));
    expect(await activeVersion()).toBe(1);
    await page.getByRole('link', { name: 'Forgot password?' }).click();
    await page.getByLabel('Email address').fill('creator@example.test');
    version = 2;
    await page.evaluate(() => window.dispatchEvent(new Event('focus')));
    await expect(page.getByRole('button', { name: 'Update app', exact: true })).toBeVisible();
    expect(await activeVersion()).toBe(1);
    await expect(page.getByLabel('Email address')).toHaveValue('creator@example.test');
    await page.getByRole('button', { name: 'Update app', exact: true }).click();
    await expect(page.getByRole('button', { name: 'Update app', exact: true })).toHaveCount(0);
    await expect.poll(activeVersion).toBe(2);
    await expect(page.getByRole('heading', { name: 'Forgot your password?' })).toBeVisible();
    await context.setOffline(true);
    await page.reload();
    await expect(page.getByRole('heading', { name: 'Forgot your password?' })).toBeVisible();
    await page.goto(origin + '/reset-password#uid=Nw&token=example');
    await expect(page.getByLabel('New password', { exact: true })).toBeVisible();
    const cached = await page.evaluate(async () => (await Promise.all((await caches.keys()).map(async (name) => (await (await caches.open(name)).keys()).map((entry) => entry.url)))).flat());
    expect(cached.filter((url) => /\/auth\/|token=|uid=/.test(url))).toEqual([]);
  } finally {
    await context.close();
    await new Promise<void>((done, fail) => server.close((error) => error ? fail(error) : done()));
  }
});
