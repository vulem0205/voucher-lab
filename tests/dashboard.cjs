// Optional real-browser check. Requires Playwright and the local server, no model files.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const {pathToFileURL} = require('node:url');
const fs = require('node:fs');

async function checkDelayedPreset(page) {
  // Hold the real response. A second click must not label old rows as a new budget.
  let release;
  const gate = new Promise(resolve => { release = resolve; });
  const route = '**/api/v1/scenario*';
  await page.route(route, async request => {
    await gate;
    await request.continue();
  }, {times: 1});
  const request = page.waitForRequest(route);
  const expand = page.locator('[data-preset="expand_40"]');
  try {
    await expand.click();
    await request;
    await expand.click();
    assert.equal(await page.locator('#analysis').getAttribute('aria-busy'), 'true');
    assert.equal(await page.locator('#method').isDisabled(), true);
    assert.match(await page.locator('#observed').innerText(), /20%.*\+4,75/);
    assert.equal(await page.locator('#slots').innerText(), '25.435');
  } finally {
    release();
  }
  await page.locator('#analysis[aria-busy="false"]').waitFor();
  assert.match(await page.locator('#observed').innerText(), /40%.*\+2,70/);
  assert.equal(await page.locator('#method').isEnabled(), true);
  assert.equal(await page.locator('#slots').innerText(), '50.870');
  assert.match(await page.locator('#net').innerText(), /\+11,54/);
  await page.locator('#reset').click();
  await page.locator('#analysis[aria-busy="false"]').waitFor();
}

async function checkLinkedControls(page) {
  const selected = page.locator('#forest .estimate[aria-pressed="true"]');
  await page.locator('.estimate[data-method="pair_dr"]').click();
  assert.equal(await page.locator('#method').inputValue(), 'pair_dr');
  await page.keyboard.press('ArrowDown');
  assert.equal(await page.locator('#method').inputValue(), 'logit_dr');
  assert.equal(await selected.getAttribute('data-method'), 'logit_dr');
  await page.keyboard.press('ArrowUp');
  assert.equal(await selected.getAttribute('data-method'), 'pair_dr');
  await page.locator('#method').selectOption('overall_dr');
  assert.equal(await selected.getAttribute('data-method'), 'overall_dr');
  for (const [preset, pattern] of [['vs_random', /6\/6 khoảng nằm hoàn toàn trên 0/],
                                   ['cost_stress', /−17,48/], ['expand_40', /\+11,54/],
                                   ['primary', /\+12,52/]]) {
    const button = page.locator('[data-preset="' + preset + '"]');
    await button.click();
    await page.locator('#analysis[aria-busy="false"]').waitFor();
    assert.equal(await button.getAttribute('aria-pressed'), 'true');
    assert.match(await page.locator(preset === 'vs_random' ? '#reading' : '#net').innerText(), pattern);
    assert.equal(await page.locator('#net .price-bar').count(), 3);
  }
}

async function checkOfflineValues(page) {
  // The API audit checks the payload. Here we check the rounded numbers users see.
  const checked = await page.evaluate(() => {
    const one = selector => document.querySelector(selector);
    const all = selector => Array.from(document.querySelectorAll(selector));
    const number = n => (n > 0 ? '+' : '') + n.toFixed(2).replace('.', ',').replace('-', '−');
    const interval = bounds => '[' + bounds.map(number).join(' đến ') + ']';
    const cases = JSON.parse(one('#cases').textContent);
    const select = one('#method');
    const primary = one('#primary').textContent;
    let count = 0;
    for (const [key, data] of Object.entries(cases)) {
      const [capacity, cost] = key.split('/');
      one('#capacity [data-value="' + capacity + '"]').click();
      one('#cost [data-value="' + cost + '"]').click();
      for (const contrast of all('#contrast button')) {
        contrast.click();
        const metric = contrast.dataset.value;
        for (const [method, values] of Object.entries(data.methods)) {
          select.value = method;
          select.dispatchEvent(new Event('change'));
          const selected = one('.estimate.selected');
          const expected = values[metric];
          if (selected.dataset.method !== method || one('#primary').textContent !== primary ||
              selected.querySelector('.num b').textContent !== number(expected.point) ||
              selected.querySelector('.num small').textContent !== interval(expected.ci)) {
            throw new Error('Forest mismatch ' + [key, metric, method].join(' '));
          }
          const rows = all('#net .price');
          for (const [i, policy] of ['U', 'R', 'random'].entries()) {
            const row = values.policies[policy];
            const [lo, hi] = row.interval;
            const badge = lo > 0 ? 'CI > 0' : hi < 0 ? 'CI < 0' : 'cắt 0';
            if (rows[i].querySelector('.price-val b').textContent !== number(row.net) ||
                rows[i].querySelector('.price-val small').textContent !== interval(row.interval) ||
                rows[i].querySelector('.ci-pill').textContent !== badge) {
              throw new Error('Net mismatch ' + [key, metric, method, policy].join(' '));
            }
          }
          count++;
        }
      }
    }
    one('#reset').click();
    return count;
  });
  assert.equal(checked, 4 * 5 * 3 * 6);
}

async function main() {
  const origin = 'http://127.0.0.1:' + (process.env.VOUCHER_PORT || '8765');
  const offline = process.argv.includes('--offline');
  fs.mkdirSync('outputs', {recursive:true});
  const output = fs.mkdtempSync(path.join('outputs', 'ui-'));
  console.log('Screenshots', output);
  const browser = await chromium.launch({channel: 'chrome', headless: true});
  const issues = [];
  try {
    const page = await browser.newPage({locale: 'vi-VN'});
    page.setDefaultTimeout(6000);
    page.on('pageerror', e => issues.push(e.message));
    page.on('console', m => {if (['error','warning'].includes(m.type())) issues.push(m.text());});
    const url = offline ? pathToFileURL(path.resolve('docs/phase06/VoucherLab.html')).href : origin;
    page.on('request', r => {
      if (offline ? r.url() !== url : new URL(r.url()).origin !== origin) issues.push(r.url());
    });
    if (offline) await page.context().setOffline(true);
    await page.goto(url);
    await page.locator('#analysis').waitFor();
    const primary = await page.locator('#primary').innerText();
    assert.match(primary, /\+4,75/);
    assert.match(await page.locator('#net').innerText(), /\+12,52/);
    assert.equal(await page.locator('#forest .estimate').count(), 6);
    for (const width of [1440,1024,768,320]) {
      await page.setViewportSize({width, height: 960});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      for (const region of ['#forest', '#net']) {
        const offsets = await page.locator(region + ' svg').evaluateAll(charts => {
          const axis = charts.at(-1).getBoundingClientRect();
          return charts.map(chart => {
            const box = chart.getBoundingClientRect();
            return Math.max(Math.abs(box.left - axis.left), Math.abs(box.right - axis.right));
          });
        });
        assert.ok(Math.max(...offsets) < 0.25, region + ' data and tick labels must share an axis');
      }
      await page.screenshot({path: path.join(output, width+'.png'), fullPage: true});
      if (offline) await checkOfflineValues(page);
    }
    if (!offline) await checkDelayedPreset(page);
    await checkLinkedControls(page);
    await page.locator('#capacity button[data-value="20"]').focus();
    await page.keyboard.press('Tab');
    await page.keyboard.press('Enter');
    await page.waitForFunction(() => document.querySelector('#slots').textContent.includes('50.870'));
    assert.equal(await page.locator('#primary').innerText(), primary);
    await page.locator('#reset').click();
    await page.waitForFunction(() => document.querySelector('#slots').textContent.includes('25.435'));
    await page.locator('#contrast button[data-value="u_minus_random"]').click();
    await page.waitForFunction(() => document.querySelector('#reading').textContent.includes('6/6 khoảng nằm hoàn toàn trên 0'));
    await page.locator('#cost button[data-value="2"]').click();
    await page.waitForFunction(() => document.querySelector('#net').textContent.includes('17,48'));
    await page.locator('#method').selectOption('pair_ipw');
    await page.waitForFunction(() => document.querySelector('#net').textContent.includes('21,04'));
    await page.locator('#reset').click();
    await page.waitForFunction(() => document.querySelector('#net').textContent.includes('12,52'));
    await page.locator('#guide').click();
    await page.locator('#methods[open]').waitFor();
    assert.deepEqual(issues, []);
    if (offline) {
      for (const cap of ['5','10','20','40']) {
        await page.locator('#capacity button[data-value="'+cap+'"]').click();
        for (const cost of ['0','0.25','0.5','1','2']) {
          await page.locator('#cost button[data-value="'+cost+'"]').click();
          const actual = await page.locator('#net').innerText();
          assert.match(actual, /U · Mức tăng/);
          assert.doesNotMatch(actual, /NaN|undefined/);
          assert.equal(await page.locator('#primary').innerText(), primary);
        }
      }
      assert.deepEqual(issues, []);
      console.log('PASS: offline file, zero remote requests, 20 scenarios, 360 display states per layout');
      return;
    }
    await page.route('**/api/v1/scenario*', r => r.abort(), {times:1});
    await page.locator('#capacity button[data-value="10"]').click();
    await page.locator('#failure').waitFor();
    assert.equal(await page.locator('#analysis').isVisible(), false);
    await page.locator('#retry').click();
    await page.locator('#analysis').waitFor();
    assert.match(await page.locator('#slots').innerText(), /12.717/);
    console.log('PASS: local requests, six intervals, four layouts, keyboard, comparison, costs, reset, retry');
  } finally {
    await browser.close();
  }
}
main().catch(err => { console.error(err); process.exitCode = 1; });
