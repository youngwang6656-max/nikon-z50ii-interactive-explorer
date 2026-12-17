import { Box3, Sphere, Vector3, type Object3D, type PerspectiveCamera } from 'three';
import type { PartManifest } from '../domain/manifest';

// Calibrated with the opaque surface pass at the seat, halfway along the
// rail and at full extraction. This is a lookup, never a render-time search.
// A package's printed face can be perpendicular to its extraction axis.
const views: [number, number, number, string][] = [
  [-0.32, 0.23, -1, '08-011 08-014 07-006'],
  [0, 0.57, -1, '08-012 08-013 07-008 07-009 07-010 07-011 06-003 07-004 07-003 07-002 07-001 06-001 08-007 08-009 08-006 04-011 04-012'],
  [-0.12, 0.4, -0.91, '07-012'],
  [0.28, -1, 0.35, '08-015 08-016'],
  [0.12, -1, 0.61, '02-007 05-001 05-006 02-004 05-003 01-007'],
  [1, 0.32, 0.32, '02-008 02-009 02-019 02-005 08-003 08-004 08-005 04-005'],
  [-0.34, -0.1, -0.94, '08-017'],
  [0.28, 1, 0.34, '02-010 06-006 04-008'],
  [-0.28, 1, 0.34, '02-015'],
  [0.32, 0.35, 1, '02-016 02-018 02-017 06-002 03-007 03-010 03-004'],
  [0.3, 1, -0.34, '02-011 02-003 08-008'],
  [0, 0.65, 1, '02-012 03-001 03-002 03-003 03-005 03-008 03-012 03-009 01-004 03-011'],
  [-0.3, 1, -0.34, '02-013 02-014 06-005'],
  [-1, 0.24, -0.35, '02-020'],
  [0.2, 1, 0.66, '06-007 06-008 06-009 04-006 04-009 06-010'],
  [0.3, 0.87, 0.4, '04-002'],
  [0.75, -1, -0.32, '05-007'],
  [-1, 0.32, 0.32, '06-004 02-006'],
  [0.24, 1, -0.69, '07-007 08-010'],
  [-0.81, 0.23, -1, '07-005'],
  [0.64, 0.32, 1, '02-002 01-002'],
  [0, -0.72, 1, '02-001'],
  [0, 0.1, -1, '08-018 05-005 05-004'],
  [0.35, -0.32, -1, '04-007'],
  [0.81, 0.23, 1, '08-001 08-002'],
  [0.34, 0.28, -1, '04-010 05-008'],
  [-0.71, 1, 0.19, '04-003'],
  [-0.55, 0.83, -0.1, '04-004'],
  [-0.6, 0.31, -1, '04-001 05-002 01-005 01-008 01-001'],
  [-0.29, 0.28, 1, '03-006'],
  [-0.12, -1, -0.61, '01-006'],
  [-0.81, 0.23, 1, '01-003'],
];
const directions = new Map(views.flatMap(([x,y,z, ids]) => {
  const direction = new Vector3(x,y,z).normalize();
  return ids.split(' ').map(id => ['Z50II-' + id, direction] as const);
}));

export function frameLesson(
  camera: PerspectiveCamera, center: Vector3, object: Object3D, part: PartManifest, released: boolean,
): boolean {
  const direction = directions.get(part.partId);
  if (!direction) return false;
  const bounds = new Box3().setFromObject(object);
  if (bounds.isEmpty()) return false;

  const sphere = bounds.getBoundingSphere(new Sphere());
  const axis = new Vector3(...part.explodeAxis).normalize();
  const half = part.explodeDistance * .5;
  const axial = Math.abs(direction.dot(axis));
  const lateral = Math.sqrt(Math.max(0, 1 - axial * axial));
  // Keep the view fixed on the midpoint. Allow for both the projected
  // stroke and the shorter perspective distance at the near end.
  const tangent = Math.tan(camera.getEffectiveFOV() * Math.PI / 360) * Math.min(1, camera.aspect);
  const distance = Math.max(.035, (sphere.radius + half * lateral) * 1.29 / tangent + half * axial);
  center.copy(sphere.center).addScaledVector(axis, released ? -half : half);
  camera.position.copy(center).addScaledVector(direction, distance);
  camera.near = Math.max(.00025, Math.min(.002, distance / 100));
  camera.far = Math.max(2, distance * 12);
  camera.updateProjectionMatrix();
  camera.lookAt(center);
  return true;
}
