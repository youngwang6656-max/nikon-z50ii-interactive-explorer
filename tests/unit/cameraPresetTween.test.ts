import { BoxGeometry, EventDispatcher, Mesh, PerspectiveCamera, Vector3 } from 'three';
import { describe, expect, it } from 'vitest';

import { CameraPresetTween, fitVisibleAssembly, frameAssembly } from '../../src/viewer/cameraPresetTween';

class FakeControls extends EventDispatcher<{ start: object }> {
  readonly target = new Vector3(0.01, -0.02, 0.03);
}

describe('camera preset tween', () => {
  it('centers an asymmetric exploded assembly between its projected side limits', () => {
    const camera = new PerspectiveCamera(29, 1, .001, 5);
    const pair = [new Mesh(new BoxGeometry(.02,.02,.02)), new Mesh(new BoxGeometry(.02,.02,.02))];
    pair[0]!.position.set(-.24, 0, -.16);
    pair[1]!.position.set(.24, 0, .16);
    const {target, distance} = fitVisibleAssembly(camera, pair, new Vector3(0,0,1), 1.1)!;
    camera.position.copy(target).add(new Vector3(0,0,distance));
    camera.lookAt(target);
    camera.updateMatrixWorld();
    const right = new Vector3(.25,0,.17).project(camera).x;
    const left = new Vector3(-.25,0,-.15).project(camera).x;
    expect(right).toBeCloseTo(1/1.1,6);
    expect(-left).toBeCloseTo(right,6);
  });

  it('opens the default view toward the exploded angle and respects a manual orbit', () => {
    const camera = new PerspectiveCamera(24, 1, 0.002, 10);
    const controls = new FakeControls();
    const tween = new CameraPresetTween(camera, controls, { reducedMotion: true });
    const direction = () => camera.position.clone().sub(controls.target).normalize();
    const open = new Vector3(0.094, 0.074, 0.205).normalize();
    const exploded = new Vector3(0.72, 0.40, 1).normalize();
    tween.start('assembled');
    tween.orientExplosion(0, 0.5);
    expect(direction().angleTo(open)).toBeGreaterThan(0);
    expect(direction().angleTo(open)).toBeLessThan(open.angleTo(exploded));
    tween.orientExplosion(0.5, 1);
    expect(direction().dot(exploded)).toBeCloseTo(1, 8);
    tween.orientExplosion(1, 0);
    expect(direction().dot(open)).toBeCloseTo(1, 8);
    tween.start('rear');
    const rear = direction();
    tween.orientExplosion(0, 1);
    expect(direction().dot(rear)).toBeCloseTo(1, 8);
  });

  it('retains a part close-up when resizing but returns to the full assembly on explicit reset', () => {
    const camera = new PerspectiveCamera(24, 1.4, 0.002, 10);
    const controls = new FakeControls();
    const body = new Mesh(new BoxGeometry(0.12, 0.09, 0.05));
    camera.position.copy(controls.target).add(new Vector3(0, 0, 0.08));
    const focus = controls.target.clone();
    camera.aspect = 0.8;
    camera.updateProjectionMatrix();
    frameAssembly(camera, controls, body, 1.4);
    expect(controls.target.toArray()).toEqual(focus.toArray());
    expect(camera.position.distanceTo(focus)).toBeCloseTo(0.1, 8);
    frameAssembly(camera, controls, body);
    expect(controls.target.length()).toBeCloseTo(0, 8);
    expect(camera.position.distanceTo(controls.target)).toBeGreaterThan(0.36);
    camera.aspect = 1.4;
    camera.updateProjectionMatrix();
    frameAssembly(camera, controls, body, 0.8);
    expect(camera.position.distanceTo(controls.target)).toBeLessThan(0.3);
  });

  it('keeps the long axis in view between opposite side presets on a narrow screen', () => {
    const camera = new PerspectiveCamera(24, 0.55, 0.002, 10);
    const controls = new FakeControls();
    const rail = new Mesh(new BoxGeometry(0.16, 0.04, 0.015));
    const tween = new CameraPresetTween(camera, controls, {
      durationMs: 400, getVisibleObjects: () => [rail],
    });
    tween.start('left');
    tween.tick(400);
    tween.start('right');
    for (let j = 0; j < 20; j++) {
      tween.tick(20);
      camera.updateMatrixWorld(true);
      const positions = rail.geometry.getAttribute('position');
      for (let i = 0; i < positions.count; i++) {
        const point = new Vector3().fromBufferAttribute(positions, i).project(camera);
        expect(Math.max(Math.abs(point.x), Math.abs(point.y))).toBeLessThan(0.96);
      }
    }
  });

  it('leaves a manual close-up smoothly and follows the moving assembly during a preset', () => {
    const camera = new PerspectiveCamera(24, 1, 0.002, 10);
    const controls = new FakeControls();
    camera.position.copy(controls.target).add(new Vector3(0, 0, 0.03));
    const body = new Mesh(new BoxGeometry(0.12, 0.09, 0.05));
    const tween = new CameraPresetTween(camera, controls, {
      durationMs: 400, getVisibleObjects: () => [body],
    });
    tween.start('rear');
    tween.tick(10);
    expect(camera.position.distanceTo(controls.target)).toBeLessThan(0.031);
    body.position.set(0.04, 0.06, 0.01);
    tween.tick(390);
    expect(controls.target.distanceTo(body.position)).toBeLessThan(1e-10);
    expect(camera.position.distanceTo(controls.target)).toBeGreaterThan(0.3);
  });

  it('frames a thin assembly by its visible extent even at a foreshortened angle', () => {
    const camera = new PerspectiveCamera(28, 1.5, 0.002, 10);
    const controls = new FakeControls();
    const rail = new Mesh(new BoxGeometry(0.16, 0.06, 0.01));
    const hidden = new Mesh(new BoxGeometry(1, 1, 1));
    hidden.visible = false;
    const tween = new CameraPresetTween(camera, controls, {
      reducedMotion: true,
      getVisibleObjects: () => [rail, hidden],
    });

    for (const preset of ['left', 'front', 'three-quarter']) {
      tween.start(preset);
      camera.updateMatrixWorld(true);
      const positions = rail.geometry.getAttribute('position');
      let maxExtent = 0;
      for (let i = 0; i < positions.count; i++) {
        const ndc = new Vector3().fromBufferAttribute(positions, i).project(camera);
        maxExtent = Math.max(maxExtent, Math.abs(ndc.x), Math.abs(ndc.y));
      }
      expect(maxExtent).toBeGreaterThan(0.8);
      expect(maxExtent).toBeLessThan(0.94);
    }
  });

  it('orbits around the assembly instead of flying through it when switching sides', () => {
    const camera = new PerspectiveCamera();
    const controls = new FakeControls();
    camera.position.copy(controls.target).add(new Vector3(0, 0.04, 0.25));
    const tween = new CameraPresetTween(camera, controls, { durationMs: 400 });
    tween.start('rear');
    tween.tick(200);
    expect(camera.position.distanceTo(controls.target)).toBeGreaterThan(0.24);
    tween.tick(200);
    expect(camera.position.z).toBeCloseTo(-0.22, 12);
  });

  it('tweens deterministically to meter-scale presets without changing the controls target', () => {
    const camera = new PerspectiveCamera();
    camera.position.set(0.165, 0.115, 0.205);
    const controls = new FakeControls();
    const targetBefore = controls.target.clone();
    const tween = new CameraPresetTween(camera, controls, { durationMs: 400 });

    tween.start('rear');
    tween.tick(100);
    const quarterPosition = camera.position.clone();
    tween.tick(300);

    expect(quarterPosition.equals(camera.position)).toBe(false);
    expect(camera.position.x).toBeCloseTo(0.01, 12);
    expect(camera.position.y).toBeCloseTo(0.02, 12);
    expect(camera.position.z).toBeCloseTo(-0.22, 12);
    expect(controls.target.equals(targetBefore)).toBe(true);
    expect(tween.active).toBe(false);
  });

  it('cancels safely when the user starts orbiting or a replacement tween starts', () => {
    const camera = new PerspectiveCamera();
    camera.position.set(0.1, 0.1, 0.1);
    const controls = new FakeControls();
    const tween = new CameraPresetTween(camera, controls, { durationMs: 100 });

    tween.start('front');
    tween.tick(40);
    tween.start('left');
    controls.dispatchEvent({ type: 'start' });
    const cancelledPosition = camera.position.clone();
    tween.tick(100);

    expect(camera.position.equals(cancelledPosition)).toBe(true);
    expect(tween.active).toBe(false);
    tween.dispose();
    controls.dispatchEvent({ type: 'start' });
  });

  it('applies immediately when reduced motion is requested and ignores starts after disposal', () => {
    const camera = new PerspectiveCamera();
    const controls = new FakeControls();
    const tween = new CameraPresetTween(camera, controls, { reducedMotion: true });

    tween.start('top');
    // Read top-deck markings from the operator side, with the front above.
    expect(camera.position.distanceTo(new Vector3(0.01, 0.23, 0.01))).toBeLessThan(1e-12);
    expect(tween.active).toBe(false);

    tween.dispose();
    const disposedPosition = camera.position.clone();
    tween.start('bottom');
    expect(camera.position.equals(disposedPosition)).toBe(true);
  });

  it('fits six presets to current visible bounds and updates the OrbitControls target', () => {
    const camera = new PerspectiveCamera(40, 0.5, 0.01, 10);
    const controls = new FakeControls();
    const visible = new Mesh(new BoxGeometry(0.2, 0.1, 0.08));
    visible.position.set(0.04, 0.02, -0.03);
    visible.updateMatrixWorld(true);
    const tween = new CameraPresetTween(camera, controls, {
      reducedMotion: true,
      getVisibleObjects: () => [visible],
    });

    for (const preset of ['front', 'rear', 'left', 'right', 'top', 'three-quarter']) {
      tween.start(preset);
      expect(camera.position.distanceTo(controls.target)).toBeGreaterThan(0.2);
      expect(camera.position.distanceTo(controls.target)).toBeLessThan(2);
    }
    expect(controls.target.x).toBeCloseTo(0.04, 12);
    expect(controls.target.y).toBeCloseTo(0.02, 12);
    expect(controls.target.z).toBeCloseTo(-0.03, 12);
  });

  it.each([0.4, 1, 2.4])(
    'keeps every visible bound corner inside NDC for aspect %s',
    (aspect) => {
      const camera = new PerspectiveCamera(40, aspect, 0.01, 10);
      const controls = new FakeControls();
      const visible = new Mesh(new BoxGeometry(0.2, 0.1, 0.08));
      visible.position.set(0.04, 0.02, -0.03);
      visible.updateMatrixWorld(true);
      const tween = new CameraPresetTween(camera, controls, {
        reducedMotion: true,
        getVisibleObjects: () => [visible],
      });
      const expectedDirections = {
        front: new Vector3(0, 0.04, 0.25).normalize(),
        rear: new Vector3(0, 0.04, -0.25).normalize(),
        left: new Vector3(-0.25, 0.04, 0).normalize(),
        right: new Vector3(0.25, 0.04, 0).normalize(),
        top: new Vector3(0, 0.25, -0.02).normalize(),
        'three-quarter': new Vector3(0.72, 0.4, 1).normalize(),
      };

      for (const [preset, expectedDirection] of Object.entries(expectedDirections)) {
        tween.start(preset);
        camera.updateProjectionMatrix();
        camera.updateMatrixWorld(true);
        const actualDirection = camera.position.clone().sub(controls.target).normalize();
        expect(actualDirection.dot(expectedDirection)).toBeGreaterThan(0.999999);
        for (const x of [-0.1, 0.1]) {
          for (const y of [-0.05, 0.05]) {
            for (const z of [-0.04, 0.04]) {
              const ndc = new Vector3(0.04 + x, 0.02 + y, -0.03 + z).project(camera);
              expect(Math.abs(ndc.x)).toBeLessThanOrEqual(1);
              expect(Math.abs(ndc.y)).toBeLessThanOrEqual(1);
              expect(ndc.z).toBeGreaterThanOrEqual(-1);
              expect(ndc.z).toBeLessThanOrEqual(1);
            }
          }
        }
      }
    },
  );
});
