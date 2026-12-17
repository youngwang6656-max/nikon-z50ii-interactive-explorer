import { describe, expect, it } from 'vitest';
import { labelLayout, visibleCenters } from '../../src/viewer/partLabels';

describe('visible surface labels', () => {
  it('anchors to a foreground pixel inside an annulus, never in its central hole', () => {
    const w = 60, h = 40;
    const rgba = new Uint8Array(w * h * 4);
    for (let row = 0; row < h; row++) for (let x = 0; x < w; x++) {
      const r = Math.hypot(22 - x, 12 - row);
      if (r >= 5 && r < 11) rgba[4 * (row * w + x)] = 4;
    }
    const centers = visibleCenters(rgba, w, h);
    expect(centers).toHaveLength(1);
    const { id, x, y, area } = centers[0]!;
    expect(id).toBe(4);
    const radius = Math.hypot(x - 22.5, y - (h - 12.5));
    expect(radius).toBeGreaterThan(6);
    expect(radius).toBeLessThan(10);
    expect(area).toBeGreaterThan(200);
  });

  it('keeps narrow-screen pointers outside their own labels', () => {
    const boxes = labelLayout([
      { id:1, x: 25, y:85, area: 180 },
      { id:2, x: 297, y:120, area: 165 },
      { id:3, x: 110, y:92, area: 230 },
    ],320,220,[1,2]);
    expect(boxes.length).toBe(3);
    for (const row of boxes.filter(r => r.id !== 3)) {
      expect(Math.abs(row.y - row.center)).toBeGreaterThanOrEqual(30);
    }
  });

  it('prefers visible selected parts and makes room for names at both edges', () => {
    const entries = Array.from({length: 25}, (_, k) => ({
      id: k + 1, x: 124 + k * 3, y: 106 + k, area: 900 - k,
    }));
    for (const width of [320, 880, 1344]) {
      const list = labelLayout(entries, width, 245, [25, 24, 50]);
      expect(list.length).toBeGreaterThanOrEqual(2);
      expect(list.map(p => p.id)).toContain(25);
      expect(list.map(p => p.id)).not.toContain(50);
      for (const item of list) {
        expect(item.center).toBeGreaterThan(15);
        expect(item.center).toBeLessThan(230);
        for (const other of list) {
          if (other.id === item.id || other.side !== item.side) continue;
          expect(Math.abs(item.center - other.center)).toBeGreaterThanOrEqual(32);
        }
      }
    }
  });
});
