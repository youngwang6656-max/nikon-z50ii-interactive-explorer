import { Matrix4, Object3D, Quaternion, Vector3 } from 'three';

import { ShutterMotion } from './shutterMotion';
import type { AssemblyState } from '../domain/assemblyState';
import type { AssemblyManifest, HingeId, PartManifest, Vec3 } from '../domain/manifest';

type Layout = 'guided' | 'spread';
export type Placement = 'physical' | Layout | {
  layout: Layout;
  baseline: Readonly<Record<string, number>>;
};
// Main joint values are unit travel. Pitch is the signed transverse angle in degrees.
export type HingePose = Partial<Record<HingeId | 'pitch', number>>;

function smoothStep(t: number): number {
  return t * t * (3 - 2 * t);
}

function displayOffset(part: PartManifest, progress: number, placement: Placement): Vec3 {
  // On switching to free mode, leave the other 99 parts exactly where the
  // user saw them. Undo and Escape also restore the original staged pose.
  const mode = typeof placement === 'string' ? placement
    : progress === placement.baseline[part.partId] ? placement.layout : 'physical';
  const end = part.presentationOffset;
  const [x, y, z] = part.explodeAxis;
  const distance = part.explodeDistance;
  if (!end || mode === 'physical' || progress === 0) {
    const d = distance * progress;
    return [x * d, y * d, z * d];
  }
  if (progress === 1) return end;
  if (mode === 'spread') return [end[0] * progress, end[1] * progress, end[2] * progress];

  // Recover linear time from GuidedSequence's eased progress. This matches
  // the cubic segments in Blender, including the axial key on frame 12.
  const t = progress < 0.5 ? Math.cbrt(progress / 4) : 1 - Math.cbrt((1 - progress) / 4);
  if (t <= 0.4) {
    const d = distance * smoothStep(t / 0.4);
    return [x * d, y * d, z * d];
  }
  const path = part.presentationPath ?? [];
  const u = (t - 0.4) / 0.6 * (path.length + 1);
  const i = Math.min(path.length, Math.floor(u));
  const a: Vec3 = path[i - 1] ?? [x * distance, y * distance, z * distance];
  const b = path[i] ?? end;
  const w = smoothStep(u - i);
  return [a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w, a[2] + (b[2] - a[2]) * w];
}

/** The exploded drawing spaces parts apart after the axial run. Moving a
 * staged part by hand returns it to its rail. Cancel just this change of
 * reference in a close-up, leaving the real pointer travel on screen. */
export function stagingShift(
  part: PartManifest, placement: Placement, before: number, after: number,
): Vector3 | null {
  if (typeof placement === 'string' || before === after) return null;
  const initial = placement.baseline[part.partId];
  if (!initial || (before !== initial && after !== initial)) return null;
  const physical = new Vector3(...displayOffset(part, initial, 'physical'));
  const staged = new Vector3(...displayOffset(part, initial, placement.layout));
  return before === initial ? physical.sub(staged) : staged.sub(physical);
}

interface AssembledTransform {
  readonly position: Vector3;
  readonly quaternion: Quaternion;
  readonly scale: Vector3;
  readonly localMatrix: Matrix4;
  readonly worldMatrix: Matrix4;
}

export class GuidedPartTransforms {
  private readonly assembledTransforms = new WeakMap<Object3D, AssembledTransform>();

  private readonly shutter: ShutterMotion | null;
  constructor(private readonly manifest: AssemblyManifest) {
    this.shutter = manifest.shutterStudy ? new ShutterMotion(manifest.shutterStudy) : null;
  }

  apply(
    state: AssemblyState,
    partIndex: ReadonlyMap<string, Object3D>,
    placement: Placement = 'physical',
    pose: HingePose = {},
    shutterFrame = 0,
  ): void {
    const rotations = new Map<string, Matrix4>();
    for (const joint of this.manifest.articulations ?? []) {
      const amount = pose[joint.id] ?? 0;
      if (!amount) continue;
      const [x, y, z] = joint.origin;
      const axis = new Vector3(...joint.axis).normalize();
      const rotation = new Matrix4().makeTranslation(x, y, z)
        .multiply(new Matrix4().makeRotationAxis(axis, amount * joint.angleDeg * Math.PI / 180))
        .multiply(new Matrix4().makeTranslation(-x, -y, -z));
      joint.partIds.forEach((id) => rotations.set(id, rotation));
      const secondary = joint.swivel;
      if (amount === 1 && secondary && pose.pitch && Number.isFinite(pose.pitch)) {
        const [x2, y2, z2] = secondary.origin;
        const [lo, hi] = secondary.rangeDeg;
        const degrees = Math.min(hi, Math.max(lo, pose.pitch));
        // Apply pitch in the closed frame *before* the parent swing, just
        // like Blender's nested pivots. The outer sleeve must stay still.
        const tilt = new Matrix4().makeTranslation(x2, y2, z2)
          .multiply(new Matrix4().makeRotationAxis(new Vector3(...secondary.axis), degrees * Math.PI / 180))
          .multiply(new Matrix4().makeTranslation(-x2, -y2, -z2));
        const both = rotation.clone().multiply(tilt);
        secondary.partIds.forEach((id) => rotations.set(id,both));
      }
    }
    const manifestOrder = new Map(this.manifest.parts.map((part, index) => [part.partId, index]));
    const entries = this.manifest.parts
      .map((part) => ({ part, object: partIndex.get(part.partId) }))
      .filter((entry): entry is { part: typeof entry.part; object: Object3D } => Boolean(entry.object))
      .sort((left, right) => this.depth(left.object) - this.depth(right.object)
        || (manifestOrder.get(left.part.partId) ?? 0) - (manifestOrder.get(right.part.partId) ?? 0));
    const indexedObjects = new Map(entries.map(({ part, object }) => [object, part.partId]));
    const assembledWorldCache = new Map<Object3D, Matrix4>();

    // Capture every new root before moving any root. For a late nested root,
    // reconstruct through ancestors' assembled matrices rather than their
    // currently exploded world matrices.
    entries.forEach(({ object }) => {
      if (this.assembledTransforms.has(object)) return;
      if (object.matrixAutoUpdate) object.updateMatrix();
      const localMatrix = object.matrix.clone();
      const worldMatrix = this.assembledWorldMatrix(object, assembledWorldCache);
      this.assembledTransforms.set(object, {
        position: object.position.clone(),
        quaternion: object.quaternion.clone(),
        scale: object.scale.clone(),
        localMatrix,
        worldMatrix,
      });
      assembledWorldCache.set(object, worldMatrix);
    });

    const parentInverse = new Matrix4();
    const desiredWorld = new Matrix4();
    const targetLocal = new Matrix4();
    entries.forEach(({ part, object }) => {
      const assembled = this.assembledTransforms.get(object)!;
      const [x, y, z] = displayOffset(part, state.progress[part.partId] ?? 0, placement);
      const blade = this.shutter?.position(object, shutterFrame, part.partId) ?? 0;
      desiredWorld.copy(assembled.worldMatrix);
      desiredWorld.elements[12] += x;
      desiredWorld.elements[13] += y + blade;
      desiredWorld.elements[14] += z;
      const rotation = rotations.get(part.partId);
      if (rotation) desiredWorld.premultiply(rotation);

      if (object.parent) {
        object.parent.updateWorldMatrix(true, false);
        parentInverse.copy(object.parent.matrixWorld).invert();
        targetLocal.multiplyMatrices(parentInverse, desiredWorld);
      } else {
        targetLocal.copy(desiredWorld);
      }

      const canRestoreExact = x === 0 && y === 0 && z === 0 && blade === 0
        && this.indexedAncestorsAreAssembled(object, indexedObjects, state);
      object.quaternion.copy(assembled.quaternion);
      object.scale.copy(assembled.scale);
      if (rotation) {
        object.matrix.copy(targetLocal);
        targetLocal.decompose(object.position, object.quaternion, object.scale);
      } else if (canRestoreExact) {
        object.position.copy(assembled.position);
        object.matrix.copy(assembled.localMatrix);
      } else {
        object.position.setFromMatrixPosition(targetLocal);
        object.matrix.copy(assembled.localMatrix);
        object.matrix.elements[12] = targetLocal.elements[12]!;
        object.matrix.elements[13] = targetLocal.elements[13]!;
        object.matrix.elements[14] = targetLocal.elements[14]!;
      }
      object.matrixWorldNeedsUpdate = true;
      object.updateWorldMatrix(false, true);
    });
  }

  private depth(object: Object3D): number {
    let depth = 0;
    for (let parent = object.parent; parent; parent = parent.parent) depth += 1;
    return depth;
  }

  private assembledWorldMatrix(
    object: Object3D,
    cache: Map<Object3D, Matrix4>,
  ): Matrix4 {
    const cached = cache.get(object);
    if (cached) return cached.clone();
    const recorded = this.assembledTransforms.get(object);
    if (recorded) return recorded.worldMatrix.clone();
    if (object.matrixAutoUpdate) object.updateMatrix();
    const result = object.parent
      ? this.assembledWorldMatrix(object.parent, cache).multiply(object.matrix)
      : object.matrix.clone();
    cache.set(object, result.clone());
    return result;
  }

  private indexedAncestorsAreAssembled(
    object: Object3D,
    indexedObjects: ReadonlyMap<Object3D, string>,
    state: AssemblyState,
  ): boolean {
    for (let parent = object.parent; parent; parent = parent.parent) {
      const partId = indexedObjects.get(parent);
      if (partId && (state.progress[partId] ?? 0) !== 0) return false;
    }
    return true;
  }
}
