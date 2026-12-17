import { describe, expect, it } from 'vitest';
import { Group } from 'three';
import source from '../../public/assembly-manifest.json';
import { parseManifest } from '../../src/domain/manifest';
import { PartDisplayController } from '../../src/viewer/partDisplayController';
import { STUDIES, StudyViews, moduleStudies } from '../../src/viewer/studyViews';

describe('local assembly studies', () => {
  const manifest = parseManifest(source);
  it('defines only real, unique roots from the delivered model', () => {
    for (const study of STUDIES) {
      const codes = new Set(study.parts);
      expect(codes.size).toBe(study.parts.length);
      expect(manifest.parts.filter(p => codes.has(p.partId))).toHaveLength(codes.size);
    }
  });
  it('addresses every printed module without omitting or duplicating a part', () => {
    const choices = moduleStudies(manifest);
    expect(choices).toHaveLength(8);
    const items = new Map(manifest.parts.map(p => [p.partId, new Group()]));
    const display = new PartDisplayController(items);
    const views = new StudyViews(display, items, manifest);
    expect(choices.flatMap(s => s.parts).sort()).toEqual([...items.keys()].sort());
    for (const [i, option] of choices.entries()) {
      views.set(option.id);
      const expected = manifest.parts.filter(p => p.moduleId === manifest.modules[i]!.moduleId).map(p => p.partId);
      expect(option.id).toBe('module-0' + (i + 1));
      expect([...items].filter(([, obj]) => obj.visible).map(([id]) => id)).toEqual(expected);
      expect(views.active?.parts).toEqual(expected);
    }
    views.set('all');
    expect([...items.values()].every(o => o.visible)).toBe(true);
  });

  it('isolates related parts, survives mesh replacement and restores a previous inspection', () => {
    const items = new Map(manifest.parts.map(p => [p.partId,new Group()]));
    const display = new PartDisplayController(items);
    const views = new StudyViews(display, items);
    const board = 'Z50II-04-001';
    const body = 'Z50II-02-001';
    display.toggleTransparency(board);
    display.toggleHidden('Z50II-07-001');
    display.toggleIsolation(body);
    views.set('board');
    expect(items.get(board)!.visible).toBe(true);
    expect(items.get('Z50II-04-002')!.visible).toBe(true);
    expect(items.get(body)!.visible).toBe(false);
    const current = display.snapshot();
    items.set(body, new Group());
    display.restore(current);
    views.sync();
    expect(items.get(body)!.visible).toBe(false);
    views.set('optics');
    expect(items.get(board)!.visible).toBe(false);
    expect(items.get('Z50II-03-009')!.visible).toBe(true);
    expect(views.contains(body)).toBe(false);
    views.set('all');
    expect(display.getState(body).isolated).toBe(true);
    expect(display.getState(board).transparent).toBe(true);
    expect(display.getState('Z50II-07-001').hidden).toBe(true);
    display.toggleIsolation(body);
    expect(items.get(board)!.visible).toBe(true);
    expect(items.get('Z50II-07-001')!.visible).toBe(false);
  });
});
