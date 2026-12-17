import { Matrix4, Mesh, Object3D, type BufferGeometry } from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

const prepared = new WeakSet<Object3D>();

/** Coalesce static machining details in part-local space before GPU upload.
 * Keep every interactive root and every nested root intact. A single screw
 * can include many threads, stamped recesses and printed legends. */
export function batchRigidDetails(
  module: Object3D,
  parts: ReadonlyMap<string, Object3D>,
): number {
  if (prepared.has(module)) return 0;
  prepared.add(module);
  module.updateWorldMatrix(true, true);
  const roots = new Set(parts.values());
  const detached = new Set<BufferGeometry>();
  let saved = 0;
  for (const [id, part] of parts) {
    const inverse = part.matrixWorld.clone().invert();
    const groups = new Map<string, Mesh[]>();
    const local = new Matrix4();
    const visit = (o: Object3D): void => {
      if (!o.visible || roots.has(o) || o.userData.partId
        || o.userData.bladeIndex !== undefined || o.userData.followerIndex !== undefined) return;
      if (o.children.length) {
        o.children.forEach(visit);
        return;
      }
      if (!(o instanceof Mesh) || Array.isArray(o.material) || o.material.transparent
        || o.morphTargetInfluences || 'isSkinnedMesh' in o || 'isInstancedMesh' in o
        || o.geometry.drawRange.count !== Infinity) return;
      if (local.multiplyMatrices(inverse, o.matrixWorld).determinant() <= 0) return;
      const g: BufferGeometry = o.geometry;
      const signature = Object.keys(g.attributes).sort().map((name) => {
        const a = g.getAttribute(name);
        return [name, a.array.constructor.name, a.itemSize, a.normalized].join(':');
      }).join('/');
      const key = [o.material.uuid, signature, !!g.index, o.renderOrder, o.layers.mask].join('|');
      let batch = groups.get(key);
      if (!batch) groups.set(key, batch = []);
      batch.push(o);
    };
    part.children.forEach(visit);
    for (const meshes of groups.values()) {
      if (meshes.length < 2) continue;
      const first = meshes[0]!;
      if (Array.isArray(first.material)) continue;
      const sources: BufferGeometry[] = meshes.map((mesh) =>
        mesh.geometry.clone().applyMatrix4(local.multiplyMatrices(inverse, mesh.matrixWorld)));
      const merged = mergeGeometries(sources, false);
      sources.forEach((g) => g.dispose());
      if (!merged) continue;
      const batch = new Mesh(merged, first.material);
      batch.name = 'DETAILS_' + id + '_' + first.material.name;
      batch.layers.mask = first.layers.mask;
      batch.renderOrder = first.renderOrder;
      batch.userData.sourceNames = meshes.map((item) => item.name);
      merged.computeBoundingBox();
      merged.computeBoundingSphere();
      for (const mesh of meshes) {
        detached.add(mesh.geometry);
        mesh.removeFromParent();
      }
      part.add(batch);
      saved += meshes.length - 1;
    }
  }
  // GLTFLoader reuses geometries. A body mesh can share a primitive with
  // another part, including one that was left alone by this pass.
  module.traverse((o) => { if (o instanceof Mesh) detached.delete(o.geometry); });
  detached.forEach((geometry) => geometry.dispose());
  return saved;
}
