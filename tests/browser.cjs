// Optional UI tests. Use the installed Chrome. Never fetch map tiles or a CDN.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { pathToFileURL } = require('node:url');
const path = require('node:path');
const site = pathToFileURL(path.resolve(process.argv[2] || '.') + path.sep).href;

async function run() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const context = await browser.newContext({ reducedMotion: 'reduce' });
    await context.route(/^https?:/, route => route.abort());
    const page = await context.newPage();
    const errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.setDefaultTimeout(6000);
    const go = slug => page.goto(site + slug, { waitUntil: 'load' });
    const visible = () => page.locator('#works .work-card:visible').count();
    const layout = async () => {
      const excess = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      assert.ok(excess <= 1, page.url() + ' horizontal overflow: ' + excess);
    };
    for (const width of [1440, 390, 320]) {
      await page.setViewportSize({ width, height: 900 });
      await go('index.html');
      await layout();
      const start = await visible();
      assert.ok(start >= 5);
      if (process.env.SHOT_DIR) {
        await page.screenshot({path: path.join(process.env.SHOT_DIR, 'home-' + width + '.png')});
      }
      assert.equal(await page.locator('main section').first().getAttribute('id'), 'works');
      const primary = page.locator('.portfolio .featured');
      assert.deepEqual(await primary.evaluateAll(cards => cards.map(c => c.dataset.slug)),
                       ['monte_carlo', 'slay_the_spire']);
      assert.equal(await page.locator('nav.nav-links a:visible').count(), 5);
      const anchors = await page.locator('nav.nav-links a').evaluateAll(links => links.map(a => a.getAttribute('href')));
      assert.ok(anchors.includes('#current') && anchors.includes('travel/index.html'));
      await page.keyboard.press('Tab');
      assert.equal(await page.locator(':focus').getAttribute('href'), '#main-content');
      await page.keyboard.press('Enter');
      await page.keyboard.press('Tab');
      assert.equal(await page.locator(':focus').getAttribute('name'), 'q');
      const demo = page.locator('.experiment');
      await demo.locator('summary').focus();
      await page.keyboard.press('Enter');
      await page.keyboard.press('Tab');
      await page.keyboard.press('Tab');
      assert.equal(await page.locator(':focus').textContent(), '运行');
      await page.keyboard.press('Enter');
      assert.match(await demo.locator('output').textContent(), /本轮估计 [0-9.]+，与 π 相差/);
      await layout();
      await page.fill('input[type=search]', 'monte carlo');
      assert.equal(await visible(), 1);
      await page.selectOption('select[name=category]', '精算');
      assert.equal(await visible(), 0);
      await page.fill('input[type=search]', '剩余寿命');
      assert.equal(await visible(), 1);
      await page.click('#article-filters [type=reset]');
      await page.waitForFunction(n => document.querySelectorAll('#works [data-slug]:not([hidden])').length === n, start);
      for (const slug of ['monte_carlo','actuarial','slay_the_spire','statistics','second_note']) {
        await go('articles/' + slug + '.html');
        await layout();
        await page.click('.article-toc summary');
        await layout();
        const anchor = page.locator('.article-toc a').last();
        const hash = await anchor.getAttribute('href');
        await anchor.click();
        assert.equal(decodeURIComponent(new URL(page.url()).hash), hash);
        assert.equal(await page.evaluate(() => Boolean(document.getElementById(decodeURIComponent(location.hash.slice(1))))), true);
      }
      await go('about.html');
      await layout();
    }
    await go('index.html');
    await page.evaluate(() => {
      for (const image of document.querySelectorAll('.travel-preview')) {
        image.loading = 'eager';
        image.src = 'data:image/webp;base64,AAAA';
      }
    });
    await page.waitForFunction(() => !document.querySelector('.travel-preview'));
    const fallback = page.locator('[aria-labelledby="travel-heading"] article > a');
    assert.equal(await fallback.count(), 2);
    for (const a of await fallback.all()) {
      assert.ok((await a.innerText()).trim());
      assert.match(await a.getAttribute('href'), /^travel\//);
    }
    await layout();
    await page.setViewportSize({ width: 390, height: 610 });
    await go('travel/kyoto-autumn-2024.html');
    assert.equal(await page.evaluate(() => !!window.L), false);
    await page.locator('#trip-map').scrollIntoViewIfNeeded();
    await page.waitForSelector('#trip-map .leaflet-control-zoom');
    await page.click('button[data-day="2024-11-30"]');
    const shots = await page.evaluate(() => window.TRAVEL_DATA.trips[0].photos.filter(p => p.date === '2024-11-30').length);
    assert.equal(await page.locator('.gallery-item:visible').count(), shots);
    await page.locator('.gallery-item:visible button').first().click();
    await page.keyboard.press('ArrowRight');
    assert.equal(await page.locator('#photo-counter').textContent(), '2 / ' + shots);
    await page.keyboard.press('Escape');
    await page.click('#gallery-reset');
    await layout();
    assert.deepEqual(errors, []);
    console.log('Passed: homepage search, categories, 5 article TOCs, desktop/mobile widths, map, gallery, keyboard.');
  } finally {
    await browser.close();
  }
}
run().catch(error => { console.error(error); process.exitCode = 1; });
