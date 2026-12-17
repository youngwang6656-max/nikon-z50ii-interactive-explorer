import { Group, Mesh, BoxGeometry, MeshStandardMaterial } from 'three';
import { describe, expect, it } from 'vitest';
import fixture from '../../public/assembly-manifest.json';
import { parseManifest, validateManifest } from '../../src/domain/manifest';
import { createAssemblyState } from '../../src/domain/assemblyState';
import { GuidedPartTransforms } from '../../src/viewer/guidedPartTransforms';
import { batchRigidDetails } from '../../src/viewer/batchDetails';
import { shutterPosition } from '../../src/viewer/shutterMotion';

describe('focal plane shutter study', () => {
  it('rejects non-monotonic frame stops and malformed blade profiles', () => {
    const model = structuredClone(fixture);
    model.shutterStudy.stops[2]![0] = -1;
    model.shutterStudy.profilesMm.pop();
    expect(validateManifest(model).some((i) => i.path.startsWith('shutterStudy'))).toBe(true);
  });
  it('keeps the same slit and exact idle pose as the native frame keys', () => {
    const manifest = parseManifest(fixture);
    const spec = manifest.shutterStudy!;
    const [front, rear] = shutterPosition(spec, 66);
    expect(front).toBeCloseTo(1.54, 8);
    expect(rear).toBeCloseTo(.46, 8);
    const root = new Group();
    const material = new MeshStandardMaterial();
    const parts = new Map(spec.curtainIds.map((id) => {
      const blades = spec.profilesMm.map(([height], i) => {
        const leaf = new Mesh(new BoxGeometry(.0265,.0027,.000036), material);
        leaf.userData.bladeIndex = i;
        leaf.position.y = (height - (i ? 15 : 0)) * .001;
        return leaf;
      });
      const main = blades[0]!;
      main.add(...blades.slice(1));
      main.userData.partId = id;
      root.add(main);
      return [id,main];
    }));
    expect(batchRigidDetails(root, parts)).toBe(0);
    const state = createAssemblyState(manifest);
    const poses = new GuidedPartTransforms(manifest);
    root.updateMatrixWorld();
    const idle = root.children.flatMap((o) => [o,...o.children]).map((o) => [...o.matrixWorld.elements]);
    for (const frame of [30,66,102,66,0]) {
      poses.apply(state, parts, 'physical', {}, frame);
      if (frame !== 66) continue;
      const [a,b] = root.children;
      expect(a!.children[5]!.matrixWorld.elements[13]! * 1000).toBeCloseTo(-4.7328, 4);
      expect(b!.matrixWorld.elements[13]! * 1000).toBeCloseTo(4.7328, 4);
    }
    expect(root.children.flatMap((o) => [o,...o.children]).map((o) => [...o.matrixWorld.elements])).toEqual(idle);
  });
});
