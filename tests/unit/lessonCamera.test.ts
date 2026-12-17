import { BoxGeometry, Mesh, PerspectiveCamera, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';
import data from '../../public/assembly-manifest.json';
import { parseManifest } from '../../src/domain/manifest';
import { frameLesson } from '../../src/viewer/lessonCamera';

const manifest = parseManifest(data);
describe('part lesson framing', () => {
  it.each([.69, 1.35, 2.18])('frames the same entire stroke from either endpoint at aspect %s', aspect => {
    const camera = new PerspectiveCamera(24,aspect,.002,10);
    const target = new Vector3();
    const item = new Mesh(new BoxGeometry(.012, .006, .009));
    for (const p of manifest.parts) {
      const axis = new Vector3(...p.explodeAxis).normalize();
      const start = new Vector3(.03,-.02,.004);
      item.position.copy(start);
      expect(frameLesson(camera,target,item,p,false), p.partId).toBe(true);
      camera.updateMatrixWorld();
      const direction = camera.getWorldDirection(new Vector3());
      expect(Math.abs(direction.dot(axis)),p.partId).toBeLessThan(.96);
      const initial = camera.position.clone();
      const aim = target.clone();
      for (const t of [0,.5,1]) {
        item.position.copy(start).addScaledVector(axis,p.explodeDistance*t);
        for (let i = 0; i < 8; i++) {
          const v = new Vector3(i & 1 ? .006 : -.006, i & 2 ? .003 : -.003, i & 4 ? .0045 : -.0045);
          v.add(item.position).project(camera);
          expect(Math.max(Math.abs(v.x),Math.abs(v.y),Math.abs(v.z)),p.partId).toBeLessThan(1);
        }
      }
      expect(frameLesson(camera,target,item,p,true),p.partId).toBe(true);
      expect(target.distanceTo(aim)).toBeLessThan(1e-8);
      expect(camera.position.distanceTo(initial)).toBeLessThan(1e-8);
    }
  });
});
