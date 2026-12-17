/** Exercise the actual self-contained deliverable via file:// with offline networking. */
import { chromium } from '@playwright/test';
import { mkdir } from 'node:fs/promises';
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';
import assert from 'node:assert/strict';

const url = pathToFileURL(resolve(process.argv[2] ?? 'release/Z50II-Offline.html')).href;
const output = resolve('runtime-results/portable');
await mkdir(output, { recursive: true });
for (const channel of process.argv.slice(3).length ? process.argv.slice(3) : ['chrome','msedge']) {
  const browser = await chromium.launch({ channel, headless: true });
  const requests = [], errors = [];
  try {
    const page = await browser.newPage({ offline:true, viewport:{width:1440,height:900}, reducedMotion:'reduce' });
    page.on('request', (request) => {
      if (!/^(blob|data):/.test(request.url()) && request.url() !== url) requests.push(request.url());
    });
    page.on('pageerror', (err) => { errors.push(err.message);console.log(err.message.slice(0,240)); });
    page.on('console', (msg) => {
      if (msg.type() === 'error') { errors.push(msg.text()); console.error(msg.text().slice(0,240)); }
    });
    await page.goto(url);
    const root = page.locator('.app-shell');
    const shot = async (name) => {
      await page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
      await page.waitForTimeout(160);
      await page.screenshot({ path:resolve(output, channel+'-'+name+'.png') });
    };
    const range = (key, value) => page.getByTestId(key).evaluate((el,v) => {
      el.value = v;
      el.dispatchEvent(new Event('input',{bubbles:true}));
      el.dispatchEvent(new Event('change',{bubbles:true}));
    },value);
    await page.waitForSelector('.viewer-host[aria-busy="false"]', { timeout: 30000 });
    await page.waitForSelector('canvas[data-environment="hdr"]');
    assert.equal(await page.locator('.load-progress').innerText(), '8 / 8');
    const capture = () => root.getAttribute('data-all-part-transform-basis');
    const assembled = await capture();
    assert.equal(Object.keys(JSON.parse(assembled)).length,100);
    await shot('assembled');
    await page.getByTestId('hinge-lcd').click();
    await page.getByTestId('hinge-flash').click();
    assert.notEqual(await capture(), assembled);
    await shot('open');
    const lateral = await capture();
    await page.getByTestId('lcd-up').click();
    assert.equal(await page.getByTestId('lcd-angle').inputValue(), '90');
    assert.notEqual(await capture(), lateral);
    await shot('tilt');
    await page.getByTestId('lcd-front').click();
    assert.equal(await capture(), lateral, 'The swivel did not return to the selfie orientation');
    await page.getByTestId('hinge-ports').click();
    await shot('ports');
    await page.getByTestId('hinge-battery').click();
    await shot('battery');
    for (const id of ['battery', 'ports', 'flash', 'lcd']) await page.getByTestId('hinge-' + id).click();
    assert.ok(await capture() === assembled, 'Closing all four hinges did not restore the original pose');
    const study = page.getByTestId('study-view');
    await study.selectOption('gate');
    await page.getByTestId('shutter-slit').click();
    assert.equal(await page.getByTestId('shutter-frame').inputValue(),'66');
    assert.equal(await page.getByTestId('shutter-phase').innerText(),'曝光狭缝');
    await shot('gate');
    await range('shutter-frame', 102);
    assert.equal(await page.getByTestId('shutter-phase').innerText(),'后帘闭合');
    await study.selectOption('board');
    await shot('board');
    await study.selectOption('all');
    await page.getByTestId('camera-preset-assembled').click();
    assert.ok(await capture() === assembled, 'A local study moved the assembly');
    await range('global-explode',1000);
    const exploded = await capture();
    assert.notEqual(exploded, assembled);
    await shot('spread');
    const labels = page.getByTestId('toggle-labels');
    await labels.click();
    await page.waitForFunction(() => document.querySelectorAll('.part-callout').length >= 5);
    await shot('annotated');
    await labels.click();
    await page.locator('.part-callout').first().waitFor({ state:'hidden' });
    await range('guided-progress',1000);
    assert.equal(await capture(), exploded);
    await study.selectOption('module-03');
    await shot('mount-group');
    await page.getByTestId('spread-toggle').click();
    assert.equal(await capture(), assembled);
    await page.getByTestId('spread-toggle').click();
    assert.equal(await capture(), exploded);
    await study.selectOption('all');
    await range('guided-progress',0);
    assert.equal(await capture(), assembled);
    await range('guided-progress', 43);
    await shot('guide');
    await page.getByTestId('guided-reverse').click();
    await page.waitForSelector('.app-shell[data-assembly-progress="0"][data-guided-playback-active="false"]');
    assert.ok(await capture() === assembled, 'Inverse animation did not restore the assembled state');
    const triangles = Number(await root.getAttribute('data-total-triangles'));
    await page.getByTestId('quality-profile').selectOption('low');
    await page.waitForFunction(() => document.querySelectorAll('.module-group[data-quality="low"]').length === 8);
    assert.equal(await capture(),assembled);
    const low = Number(await root.getAttribute('data-total-triangles'));
    assert.ok(low>0 && low<triangles);
    await page.getByTestId('mode-free').click();
    await page.getByLabel('搜索相机部件').fill('Z50II-08-011');
    await page.getByTestId('part-Z50II-08-011').click();
    await range('part-progress',550);
    assert.notEqual(await capture(),assembled);
    await page.getByTestId('undo-move').click();
    assert.equal(await capture(),assembled);
    await page.setViewportSize({width:390,height:844});
    await page.evaluate(() => window.scrollTo(0,0));
    await shot('phone');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.keyboard.press('Escape');
    await page.setViewportSize({width:320,height:740});
    await study.selectOption('gate');
    await page.getByTestId('shutter-slit').click();
    await page.evaluate(() => window.scrollTo(0,0));
    await shot('small');
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    assert.deepEqual(requests,[]);
    assert.deepEqual(errors,[]);
    console.log(channel, 'offline pass', {triangles,low,externalRequests:requests.length});
  } finally {
    await browser.close();
  }
}
