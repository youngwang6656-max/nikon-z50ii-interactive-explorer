import { describe, expect, it } from 'vitest';
import fixture from '../fixtures/assembly-manifest.valid.json';
import exportedManifest from '../../public/assembly-manifest.json';
import { parseManifest, validateManifest } from '../../src/domain/manifest';

describe('manifest contract', () => {
  it('parses the valid fixture', () => {
    const manifest = parseManifest(fixture);
    expect(manifest.schemaVersion).toBe(1);
    expect(manifest.parts).toHaveLength(2);
  });

  it('parses the complete modular browser export', () => {
    const manifest = parseManifest(exportedManifest);
    expect(manifest.modules).toHaveLength(8);
    expect(manifest.parts).toHaveLength(100);
    expect(manifest.steps.map(({ step }) => step)).toEqual(
      Array.from({ length: 40 }, (_, index) => index + 1),
    );
  });

  it('checks presentation vectors and all articulated member references', () => {
    const raw = structuredClone(exportedManifest);
    raw.parts[0]!.presentationOffset[0] = NaN;
    raw.articulations[0]!.axis = [1, 1, 1];
    raw.articulations[0]!.partIds.push('Z50II-99-001');
    raw.articulations.push(structuredClone(raw.articulations[1]!));
    expect(validateManifest(raw).map((issue) => issue.code)).toEqual(
      expect.arrayContaining(['shape', 'non-unit-axis', 'duplicate-id']),
    );
    expect(() => parseManifest(raw)).toThrow('unknown hinge member');
  });

  it('rejects invalid secondary LCD axes, ranges and unrelated members', () => {
    const raw = structuredClone(exportedManifest);
    const tilt = raw.articulations.find((entry) => entry.id === 'lcd')!.swivel!;
    const original = structuredClone(tilt);
    for (const patch of [{ axis:[0,1,0] }, { rangeDeg:[0,380] }, { partIds:['Z50II-02-001'] }]) {
      Object.assign(tilt, original, patch);
      expect(() => parseManifest(raw)).toThrow(/swivel/);
    }
  });

  it.each(['duplicate-id', 'missing-dependency', 'non-unit-axis', 'dependency-cycle'])
  ('rejects %s', (kind) => {
    const broken = structuredClone(fixture);
    const first = broken.parts[0]!;
    const second = broken.parts[1]!;
    if (kind === 'duplicate-id') second.partId = first.partId;
    if (kind === 'missing-dependency') second.dependsOn = ['missing'];
    if (kind === 'non-unit-axis') first.explodeAxis = [2, 0, 0];
    if (kind === 'dependency-cycle') {
      first.dependsOn = [second.partId];
      second.dependsOn = [first.partId];
    }
    expect(validateManifest(broken).map((issue) => issue.code)).toContain(kind);
  });
});
