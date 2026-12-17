import { Box3, BoxGeometry, Group, Mesh, MeshStandardMaterial, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import { batchRigidDetails } from '../../src/viewer/batchDetails';
import { collectSceneMetrics } from '../../src/viewer/createRenderer';

describe('rigid camera detail batches', () => {
  it('keeps each part and its geometry, material, world coordinates and picking boundary', () => {
    const module = new Group();
    const steel = new MeshStandardMaterial();
    const source = new BoxGeometry(.002, .003, .004);
    const root = new Mesh(source, steel);
    root.userData.partId = 'flange';
    root.position.set(.008, -.003, .002);
    root.rotation.x = Math.PI / 2;
    module.add(root);
    const child = new Group();
    child.rotation.y = .23;
    child.position.z = .005;
    root.add(child);
    const nested = new Mesh(source, steel);
    nested.userData.partId = 'retainer';
    root.add(nested);
    const glass = new MeshStandardMaterial({ transparent: true });
    const cover = new Mesh(source, glass);
    root.add(cover, new Mesh(source, glass));
    for (const x of [-.02, 0, .02]) {
      const contact = new Mesh(source, steel);
      contact.position.x = x;
      contact.rotation.z = x * 10;
      child.add(contact);
    }
    const before = new Box3().setFromObject(module, true);
    const triangles = collectSceneMetrics(module).triangles;
    const parts = new Map([['flange', root], ['retainer', nested]]);
    expect(batchRigidDetails(module, parts)).toBe(2);
    expect(batchRigidDetails(module, parts)).toBe(0);
    expect(collectSceneMetrics(module).triangles).toBe(triangles);
    const bounds = new Box3().setFromObject(module, true);
    expect(bounds.min.distanceTo(before.min)).toBeLessThan(1e-8);
    expect(bounds.max.distanceTo(before.max)).toBeLessThan(1e-8);
    expect(root.geometry).toBe(source);
    expect(nested.parent).toBe(root);
    expect(cover.parent).toBe(root);
    expect(root.children.filter((o) => o instanceof Mesh && o.material === glass)).toHaveLength(2);
    const batch = root.children.find((o) => o.name.startsWith('DETAILS_')) as Mesh;
    expect(batch.material).toBe(steel);
    expect(batch.geometry.index!.count).toBe(3 * source.index!.count);
    const p = batch.getWorldPosition(new Vector3());
    root.position.x += .04;
    expect(batch.getWorldPosition(new Vector3()).x - p.x).toBeCloseTo(.04, 9);
  });
});
