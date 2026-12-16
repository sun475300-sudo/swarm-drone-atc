// Use a local server by default, or point SDACS_SITE_URL at the published Pages directory.
import assert from 'node:assert/strict';
import { chromium } from 'playwright';

const base = new URL(process.env.SDACS_SITE_URL || 'http://127.0.0.1:8123/docs/');
const browser = await chromium.launch();
const errors = [];
try {
  const page = await browser.newPage({ locale: 'en-US' });
  page.on('pageerror', e => errors.push(e.message));
  page.on('response', r => { if (r.status() >= 400) errors.push(r.status() + ' ' + r.url()); });
  const home = new URL('index.html', base);
  const demo = new URL('sky-signal.html', base);
  const language = () => page.locator('html').getAttribute('lang');
  const status = () => page.locator('.status').getAttribute('data-signal');
  const fit = async width => {
    await page.setViewportSize({ width, height: 860 });
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), 'Overflow at ' + width);
  };
  await page.goto(home.href);
  assert.equal(await language(), 'en');
  assert.match(await page.locator('h1').innerText(), /Traffic lights/);
  await page.locator('#themeBtn').click();
  const theme = await page.locator('html').getAttribute('data-theme');
  await page.locator('#langBtn').click();
  await page.reload();
  assert.equal(await language(), 'ko');
  assert.equal(await page.locator('html').getAttribute('data-theme'), theme);
  for (const width of [1440, 1024, 768, 390, 320]) await fit(width);

  const menu = page.locator('#menuBtn');
  await menu.click();
  assert.equal(await menu.getAttribute('aria-expanded'), 'true');
  await page.keyboard.press('Escape');
  assert.equal(await menu.getAttribute('aria-expanded'), 'false');
  const item = page.locator('.gallery-item').first();
  await item.focus();
  await item.press('Enter');
  assert(await page.locator('#lightbox').isVisible());
  await page.keyboard.press('Escape');
  await page.locator('#lightbox').waitFor({ state: 'hidden' });
  assert(await item.evaluate(node => document.activeElement === node));
  await page.evaluate(() => document.querySelectorAll('img').forEach(img => { img.loading = 'eager'; }));
  await page.waitForFunction(() => [...document.images].every(img => !img.src || (img.complete && img.naturalWidth > 0)));
  for (const [i, expected] of ['red', 'amber', 'green'].entries()) {
    await page.locator('.plan').nth(i).click();
    await page.waitForURL(url => url.pathname === demo.pathname && url.searchParams.get('plan') === String(i));
    assert.equal(await language(), 'ko');
    assert.equal(await status(), expected);
    assert.equal(await page.locator('.plans button').nth(i).getAttribute('aria-pressed'), 'true');
    await page.locator('#home').click();
    await page.waitForURL(url => url.pathname === home.pathname && url.hash === '#problem');
  }
  await page.locator('#langBtn').click();
  await page.locator('.hero [data-signal]').click();
  await page.waitForURL(url => url.pathname === demo.pathname && url.searchParams.get('lang') === 'en');
  assert.equal(await language(), 'en');
  for (const width of [1440, 768, 390, 320]) await fit(width);
  for (const lang of ['en', 'ko']) {
    assert.equal(await language(), lang);
    const results = await page.evaluate(() => {
      const rows = [];
      for (let a = 0; a <= 40; a += 5) {
        for (let b = 0; b <= 45; b += 5) {
          for (const [id, value] of [['a', a], ['b', b]]) {
            const input = document.getElementById(id);
            input.value = value;
            input.dispatchEvent(new Event('input'));
          }
          rows.push([a, b, document.querySelector('.status').dataset.signal,
            document.querySelector('#overlap').hidden, document.querySelector('#reason').textContent]);
        }
      }
      return rows;
    });
    assert.equal(results.length, 90);
    for (const [a, b, light, hidden, reason] of results) {
      const overlap = Math.max(0, Math.min(a + 20, b + 15) - Math.max(a, b));
      assert.equal(light, overlap ? 'red' : b > 15 ? 'amber' : 'green');
      assert.equal(hidden, !overlap);
      assert.ok(reason.startsWith(lang === 'ko' ? '중복 ' + overlap + '분' : overlap + ' min overlap'));
      assert.ok(reason.endsWith(b > 15 ? (b - 15) + (lang === 'ko' ? '분 초과' : ' min late')
        : lang === 'ko' ? '기한 내' : 'on time'));
    }
    await page.locator('#language').click();
  }
  await page.goto(new URL('sky-signal.html?lang=ko&plan=invalid', base).href);
  assert.equal(await status(), 'red');
  assert.equal(await language(), 'ko');
  await page.addInitScript(() => {
    Object.defineProperty(window, 'localStorage', { get() { throw new Error('Storage disabled'); } });
  });
  await page.goto(new URL('index.html?lang=ko', base).href);
  await page.locator('#langBtn').click();
  assert.equal(await language(), 'en');
  await page.locator('#themeBtn').click();
  await page.locator('.plan').last().click();
  await page.waitForURL(url => url.pathname === demo.pathname);
  assert.equal(await status(), 'green');
  assert.equal(await language(), 'en');
  assert.deepEqual(errors, []);
  console.log('PASS', base.href, '3 schedules, 90 combinations × 2 languages, mobile menu, gallery, theme, blocked storage.');
} finally {
  await browser.close();
}
