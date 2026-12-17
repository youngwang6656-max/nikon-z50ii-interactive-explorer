import type { Object3D } from 'three';
import type { ShutterStudy } from '../domain/manifest';

// Frames are relative to the macro shot. The manifest carries the same keys
// used by the Blender camera marker, including the return of each curtain.
export function shutterPosition(spec: ShutterStudy, frame: number): [number, number] {
  if (frame <= 0 || frame >= spec.last - spec.first) return [0,0];
  const stops = spec.stops;
  const next = stops.findIndex(([at]) => at >= frame);
  if (next < 1) return [0,0];
  const a = stops[next-1]!, b = stops[next]!;
  const t = (frame - a[0]) / (b[0] - a[0]);
  return [a[1] + t * (b[1] - a[1]), a[2] + t * (b[2] - a[2])];
}

function offset(spec: ShutterStudy, index: number, state: number): number {
  const [top, closed, lower] = spec.profilesMm[index]!;
  return .001 * (state <= 1 ? (closed-top)*state : closed-top + (lower-closed)*(state-1));
}

export class ShutterMotion {
  private readonly rest = new WeakMap<Object3D, number>();
  constructor(private readonly spec: ShutterStudy) {}

  position(root: Object3D, frame: number, id: string): number {
    const order = this.spec.curtainIds.indexOf(id);
    if (order < 0) return 0;
    const value = shutterPosition(this.spec, frame)[order]!;
    const travel = offset(this.spec, 0, value);
    for (const child of root.children) {
      const index = child.userData.bladeIndex ?? child.userData.followerIndex;
      if (!Number.isInteger(index) || !this.spec.profilesMm[index]) continue;
      if (!this.rest.has(child)) this.rest.set(child, child.position.y);
      child.position.y = this.rest.get(child)! + (offset(this.spec, index, value) - travel);
      child.updateMatrix();
    }
    return travel;
  }
}
