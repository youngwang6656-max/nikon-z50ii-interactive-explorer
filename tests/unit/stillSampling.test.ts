import { PerspectiveCamera, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { sampleCount, stillOffsets, sampleProjection } from '../../src/viewer/stillSampling';

describe('static subpixel sampling', () => {
  it('preserves the original projection at the center and after each pair', () => {
    expect(stillOffsets[0]).toEqual([0, 0]);
    const sum = [0, 0];
    stillOffsets.forEach(([x, y], i) => {
      expect(Math.max(Math.abs(x), Math.abs(y))).toBeLessThan(0.5);
      sum[0]! += x;
      sum[1]! += y;
      if (!(i % 2)) expect(sum).toEqual([0, 0]);
    });
    expect(new Set(stillOffsets.map((p) => String(p))).size).toEqual(stillOffsets.length);
  });

  it('uses a single additional HDR texture up to a 20 MiB ceiling', () => {
    expect(sampleCount('low', 640, 480)).toBe(0);
    expect(sampleCount('high', 960, 720)).toBeGreaterThanOrEqual(5);
    expect(sampleCount('high', 1920, 1080)).toBeGreaterThan(0);
    expect(sampleCount('high', 3840, 2160)).toBe(0);
  });

  it('restores the exact picking projection even when a draw fails', () => {
    const camera = new PerspectiveCamera(33, 1.5, 0.002, 10);
    camera.setViewOffset(1200, 800, 7, 11, 900, 600);
    const original = camera.projectionMatrix.clone();
    const inverse = camera.projectionMatrixInverse.clone();
    const v = new Vector3(0, 0, -0.2);
    const center = v.clone().project(camera);
    expect(() => sampleProjection(camera, 900, 600, 1, () => {
      const sample = v.clone().project(camera);
      expect(Math.abs(sample.x - center.x) * 450).toBeCloseTo(Math.abs(stillOffsets[1][0]), 6);
      expect(sample.clone().unproject(camera).distanceTo(v)).toBeLessThan(1e-9);
      throw new Error('test render failure');
    })).toThrow('test render failure');
    expect(camera.projectionMatrix).toEqual(original);
    expect(camera.projectionMatrixInverse).toEqual(inverse);
  });
});
