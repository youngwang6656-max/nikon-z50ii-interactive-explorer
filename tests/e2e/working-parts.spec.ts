import { expect, test, type Page } from '@playwright/test';

async function matrices(page: Page): Promise<Record<string, number[]>> {
  const root = page.locator('.app-shell');
  return JSON.parse((await root.getAttribute('data-all-part-transform-basis'))!);
}

async function progress(page: Page, name: string, value: number) {
  await page.getByTestId(name).evaluate((input, fraction) => {
    const slider = input as HTMLInputElement;
    slider.value = String(Number(slider.max) * fraction);
    slider.dispatchEvent(new Event('input', { bubbles: true }));
    slider.dispatchEvent(new Event('change', { bubbles: true }));
  }, value);
}

test('operates all four mechanisms, restores them and stages all parts identically in both overviews', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/');
  const shell = page.locator('.app-shell');
  await expect(page.locator('.viewer-host')).toHaveAttribute('aria-busy', 'false', { timeout: 30_000 });
  const start = await matrices(page);
  expect(Object.keys(start)).toHaveLength(100);
  const lcd = page.getByTestId('hinge-lcd');
  const flash = page.getByTestId('hinge-flash');
  await lcd.click();
  await expect(shell).toHaveAttribute('data-hinge-moving', 'true');
  await lcd.click();
  await expect(shell).toHaveAttribute('data-hinge-moving', 'false');
  expect(await matrices(page)).toEqual(start);
  await lcd.focus();
  await page.keyboard.press('Enter');
  await flash.click();
  await expect(shell).toHaveAttribute('data-hinge-moving', 'false');
  const opened = await matrices(page);
  const changed = Object.keys(start).filter((id) => JSON.stringify(start[id]) !== JSON.stringify(opened[id]));
  expect(changed.sort()).toEqual(['Z50II-06-007', 'Z50II-06-008', 'Z50II-07-002',
    'Z50II-07-003', 'Z50II-07-004', 'Z50II-07-006']);
  const ports = page.getByTestId('hinge-ports');
  const battery = page.getByTestId('hinge-battery');
  await ports.click();
  await expect(shell).toHaveAttribute('data-hinge-moving', 'false');
  const access = await matrices(page);
  expect(access['Z50II-02-008']).not.toEqual(start['Z50II-02-008']);
  expect(access['Z50II-02-009']).not.toEqual(start['Z50II-02-009']);
  expect(access['Z50II-08-001']).toEqual(start['Z50II-08-001']);
  await battery.click();
  await expect(shell).toHaveAttribute('data-hinge-moving', 'false');
  const allOpen = await matrices(page);
  expect(allOpen['Z50II-02-007']).not.toEqual(start['Z50II-02-007']);
  expect(allOpen['Z50II-05-001']).toEqual(start['Z50II-05-001']);
  await page.getByTestId('quality-profile').selectOption('low');
  await expect(page.locator('.module-group[data-quality="low"]')).toHaveCount(8, { timeout: 30_000 });
  expect(await matrices(page)).toEqual(allOpen);
  await progress(page, 'global-explode', 1);
  await expect(lcd).toBeDisabled();
  await expect(ports).toBeDisabled();
  await expect(battery).toHaveAttribute('aria-pressed','false');
  await expect(flash).toHaveAttribute('aria-pressed','false');
  const spread = await matrices(page);
  await progress(page, 'guided-progress', 1);
  expect(await matrices(page)).toEqual(spread);
  await progress(page, 'guided-progress', 0);
  expect(await matrices(page)).toEqual(start);
  await expect(lcd).toBeEnabled();
  expect(errors).toEqual([]);
});

test('hinge controls remain usable by touch with reduced motion', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.locator('.viewer-host')).toHaveAttribute('aria-busy', 'false', { timeout: 30_000 });
  const start = await matrices(page);
  const flash = page.getByTestId('hinge-flash');
  await expect(flash).toBeInViewport();
  await expect(page.getByTestId('hinge-battery')).toBeInViewport();
  await flash.click();
  await expect(page.locator('.app-shell')).toHaveAttribute('data-hinge-moving', 'false');
  expect((await matrices(page))['Z50II-06-008']).not.toEqual(start['Z50II-06-008']);
  await expect(flash).toHaveText('收起闪光灯');
  await flash.click();
  expect(await matrices(page)).toEqual(start);
  expect(await flash.evaluate((btn) => btn.getBoundingClientRect().height)).toBeGreaterThanOrEqual(44);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});

test('opens each indexed module and reverses a one-click spread without drift', async ({page}) => {
  await page.goto('/');
  const root = page.locator('.app-shell');
  const study = page.getByTestId('study-view');
  const spread = page.getByTestId('spread-toggle');
  await expect(spread).toBeEnabled({timeout:30_000});
  const home=await matrices(page);
  await study.selectOption('module-03');
  await expect(root).toHaveAttribute('data-camera-tween-active','false');
  await spread.click();
  await expect(root).toHaveAttribute('data-assembly-progress','1');
  await expect(spread).toHaveText('收拢整机');
  const exploded=await matrices(page);
  await page.getByTestId('toggle-labels').click();
  const labels=page.locator('.part-callout');
  await expect(labels.first()).toBeVisible();
  expect(await labels.evaluateAll(nodes=>nodes.every(node=>node.getAttribute('data-part-id')?.startsWith('Z50II-03-')))).toBe(true);
  await spread.click();
  await expect(root).toHaveAttribute('data-assembly-progress','0');
  expect(await matrices(page)).toEqual(home);
  await spread.click();
  await page.waitForFunction(() => Number(document.querySelector('.app-shell')!.getAttribute('data-assembly-progress')) > 0);
  await spread.click();
  await expect(root).toHaveAttribute('data-assembly-progress','0');
  expect(await matrices(page)).toEqual(home);
  await page.setViewportSize({width:320,height:740});
  await page.getByTestId('mode-free').click();
  await study.selectOption('module-08');
  await spread.click();
  await expect(root).toHaveAttribute('data-assembly-progress','1');
  expect(await matrices(page)).toEqual(exploded);
  expect(await page.evaluate(()=>document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  for (const width of [320,390,981,1024]) {
    await page.setViewportSize({ width, height:740 });
    await expect.poll(() => page.locator('.viewer-region').evaluate(root => {
      const area = root.getBoundingClientRect();
      return [...root.querySelectorAll('.viewer-host,.hud-actions,.hinge-row button:not([hidden])')].every(node => {
        const rect = node.getBoundingClientRect();
        return !rect.width || (rect.left >= area.left-1 && rect.right <= area.right+1);
      });
    })).toBe(true);
  }
  await spread.click();
  await expect(root).toHaveAttribute('data-assembly-progress','0');
  expect(await matrices(page)).toEqual(home);
});

test('switches studies and preserves the untouched poses after a free move', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const root = page.locator('.app-shell');
  const study = page.getByTestId('study-view');
  await expect(study).toBeEnabled({ timeout: 30_000 });
  await progress(page, 'global-explode', 1);
  const spread = await matrices(page);
  const plates = Array.from({length:8}, (_,i) => 'module-0'+(i+1));
  for (const id of ['board', 'gate', 'optics', 'finder', 'io', 'media', 'monitor', ...plates, 'all']) {
    await study.selectOption(id);
    await expect(root).toHaveAttribute('data-study', id);
  }
  await page.getByTestId('mode-free').click();
  expect(await matrices(page)).toEqual(spread);
  const target = 'Z50II-08-011';
  await page.getByLabel('搜索相机部件').fill(target);
  await page.getByTestId('part-' + target).click();
  await progress(page, 'part-progress', 0.41);
  const after = await matrices(page);
  expect(Object.keys(spread).filter((id) =>
    JSON.stringify(after[id]) !== JSON.stringify(spread[id]))).toEqual([target]);
  await page.getByTestId('undo-move').click();
  expect(await matrices(page)).toEqual(spread);
  await page.setViewportSize({ width: 320, height: 640 });
  await study.selectOption('board');
  const hud = await page.locator('.viewport-hud').boundingBox();
  const canvas = await page.locator('.viewer-canvas').boundingBox();
  expect(hud!.y + hud!.height).toBeLessThanOrEqual(canvas!.y + 1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test('opens, tilts, interrupts and docks the screen across both axes', async ({page}) => {
  await page.goto('/');
  await expect(page.getByTestId('study-view')).toBeEnabled({timeout:30_000});
  const start = await matrices(page);
  const open = page.getByTestId('hinge-lcd');
  const pitch = page.getByTestId('lcd-angle');
  const root = page.locator('.app-shell');
  const settled = () => expect(root).toHaveAttribute('data-hinge-moving','false');
  await expect(pitch).toBeHidden();
  await open.click();
  await settled();
  const lateral = await matrices(page);
  await expect(pitch).toHaveValue('0');
  await page.getByTestId('lcd-up').click();
  await settled();
  await expect(pitch).toHaveValue('90');
  const upward = await matrices(page);
  expect(Object.keys(upward).filter((id) => JSON.stringify(lateral[id]) !== JSON.stringify(upward[id])).sort())
    .toEqual(['Z50II-07-002','Z50II-07-003','Z50II-07-004']);
  await page.getByTestId('lcd-rear').click();
  await open.click();
  await settled();
  await expect(pitch).toBeHidden();
  expect(await matrices(page)).toEqual(start);
  await page.emulateMedia({reducedMotion:'reduce'});
  await page.setViewportSize({width:320,height:740});
  await page.getByTestId('study-view').selectOption('monitor');
  await open.click();
  await settled();
  await pitch.evaluate((e) => { const el = e as HTMLInputElement; el.value='-48'; el.dispatchEvent(new Event('input')); });
  await expect(pitch).toHaveValue('-48');
  await expect(page.getByTestId('lcd-front')).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await progress(page,'guided-progress',.05);
  await expect(pitch).toBeHidden();
  await progress(page,'guided-progress',0);
  expect(await matrices(page)).toEqual(start);
});

test('labels the visible surfaces, selects a name and refreshes on cutaway and resize', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  await expect(page.locator('.load-progress')).toHaveText('8 / 8', {timeout:30_000});
  const toggle = page.getByTestId('toggle-labels');
  const labels = page.locator('.part-callout');
  await expect(labels).toHaveCount(0);
  await toggle.click();
  await expect.poll(() => labels.count()).toBeGreaterThanOrEqual(4);
  await expect(page.locator('.part-callout[data-part-id="Z50II-04-001"]')).toHaveCount(0);
  await progress(page, 'global-explode', 1);
  await expect.poll(() => labels.count()).toBeGreaterThanOrEqual(6);
  const label = page.locator('.part-callout[data-part-id="Z50II-04-001"]');
  await label.click();
  await expect(page.getByTestId('part-name-zh')).toHaveText('主电路板');
  await expect(label).toHaveAttribute('aria-pressed','true');
  await page.getByTestId('hide-selected').click();
  await expect(label).toHaveCount(0);
  await page.getByTestId('visibility-reset').click();
  await expect(label).toBeVisible();
  await progress(page,'global-explode',0);
  await page.getByTestId('study-view').selectOption('board');
  await expect(label).toBeVisible();
  await page.getByTestId('cutaway-toggle').click();
  await expect.poll(() => labels.count()).toBeGreaterThan(0);
  await page.getByTestId('cutaway-toggle').click();
  await page.setViewportSize({width:320,height:680});
  await expect.poll(() => labels.count()).toBeGreaterThan(0);
  await expect(toggle).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
  await toggle.click();
  await expect(labels).toHaveCount(0);
});

test('finds the selected part in the guide and prepares its exact free practice state', async ({ page }) => {
  await page.emulateMedia({ reducedMotion:'reduce' });
  await page.goto('/');
  await expect(page.locator('.viewer-host')).toHaveAttribute('aria-busy', 'false', { timeout: 30_000 });
  const id = 'Z50II-03-009';
  const root = page.locator('.app-shell');
  const all = await matrices(page);
  await page.getByTestId('study-view').selectOption('gate');
  await page.getByLabel('搜索相机部件').fill(id);
  await page.getByTestId('part-' + id).click();
  await expect(page.getByTestId('part-travel')).toHaveText('向前 · 25 mm');
  await page.getByTestId('part-guide').click();
  await expect(root).toHaveAttribute('data-study', 'all');
  await expect(root).toHaveAttribute('data-guided-playback-active','false');
  await expect(page.getByTestId('guided-step-title')).toContainText('DX 感光元件');
  await expect(page.getByTestId('guided-progress')).toHaveValue('910');
  expect((await matrices(page))[id]![14]! - all[id]![14]!).toBeCloseTo(.025, 5);

  await page.getByTestId('part-practice').click();
  await expect(root).toHaveAttribute('data-interaction-mode','free');
  await expect(page.getByTestId('part-progress')).toBeEnabled();
  await expect(page.getByTestId('part-progress')).toHaveValue('0');
  const before = await matrices(page);
  expect(before[id]).toEqual(all[id]);
  expect(before['Z50II-03-010']).not.toEqual(all['Z50II-03-010']);
  expect(before['Z50II-01-001']).toEqual(all['Z50II-01-001']);
  await progress(page, 'part-progress', 0.7);
  const after = await matrices(page);
  expect(Object.keys(before).filter((key) => JSON.stringify(before[key]) !== JSON.stringify(after[key]))).toEqual([id]);
  expect(after[id]![14]!-before[id]![14]!).toBeCloseTo(.0175, 5);
  await page.getByTestId('undo-move').click();
  expect(await matrices(page)).toEqual(before);
  await page.setViewportSize({ width: 320, height: 730 });
  await page.getByTestId('part-guide').click();
  await expect(root).toHaveAttribute('data-interaction-mode','guided');
  await expect(page.getByTestId('part-progress')).toBeDisabled();
  await expect(page.getByTestId('guided-progress')).toHaveValue('910');
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});

test('scrubs the mechanical shutter without changing the disassembly progress', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.goto('/');
  const study = page.getByTestId('study-view');
  await expect(study).toBeEnabled({ timeout: 30_000 });
  const start = await matrices(page);
  const scrub = page.getByTestId('shutter-frame');
  await expect(scrub).toBeHidden();
  await study.selectOption('gate');
  await expect(scrub).toBeVisible();
  await progress(page, 'shutter-frame', 66 / 156);
  const exposed = await matrices(page);
  const changed = Object.keys(start).filter((key) => JSON.stringify(start[key]) !== JSON.stringify(exposed[key]));
  expect(changed.sort()).toEqual(['Z50II-03-006', 'Z50II-03-007']);
  await expect(page.locator('.app-shell')).toHaveAttribute('data-assembly-progress', '0');
  await expect(page.getByTestId('shutter-phase')).toHaveText('曝光狭缝');
  await page.getByTestId('quality-profile').selectOption('low');
  await expect(page.locator('.module-group[data-quality="low"]')).toHaveCount(8, { timeout: 30_000 });
  expect(await matrices(page)).toEqual(exposed);
  await page.getByTestId('shutter-play').click();
  await expect.poll(async () => Number(await scrub.inputValue())).toBeGreaterThan(66);
  await page.getByTestId('shutter-play').click();
  await expect(page.getByTestId('shutter-play')).toHaveAttribute('aria-pressed', 'false');
  await study.selectOption('board');
  expect(await matrices(page)).toEqual(start);
  await study.selectOption('gate');
  await page.getByTestId('shutter-slit').click();
  expect(await matrices(page)).toEqual(exposed);
  await progress(page, 'global-explode', .5);
  await expect(scrub).toBeDisabled();
  await progress(page, 'global-explode', 0);
  expect(await matrices(page)).toEqual(start);
  await expect(scrub).toBeEnabled();
  await page.setViewportSize({ width: 320, height: 700 });
  await expect(page.getByTestId('shutter-play')).toBeInViewport();
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(320);
});
