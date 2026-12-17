import {
  BoxGeometry,
  Group,
  Mesh,
  MeshLambertMaterial,
  MeshStandardMaterial,
  PerspectiveCamera,
  Plane,
  PointLight,
  Scene,
  Texture,
  Vector2,
  Vector3,
} from 'three';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutlinePass } from 'three/examples/jsm/postprocessing/OutlinePass.js';
import { describe, expect, it, vi } from 'vitest';

import {
  alignStudioPanorama,
  chooseStudioSamples,
  createStudioFallbackRoom,
  setPostprocessingCutaway,
  StudioShadowState,
  collectSceneMetrics,
  loadEnvironmentWithFallback,
} from '../../src/viewer/createRenderer';

describe('renderer recovery', () => {
  it('widens the key and floor shadow only while remote parts need it', () => {
    const shadows = new StudioShadowState();
    const body = new Mesh(new BoxGeometry(0.14, 0.10, 0.07));
    const display = new Mesh(new BoxGeometry(0.08, 0.05, 0.005));
    const root = new Group().add(body, display);
    display.position.set(0.04, 0.08, -0.372);
    root.updateMatrixWorld();
    expect(shadows.update(root).span).toBeGreaterThan(0.38);
    display.visible = false;
    expect(shadows.update(root).span).toBeCloseTo(0.19, 6);
  });

  it('keeps the ambient shadow floor below moving parts and ignores hidden parts', () => {
    const shadows = new StudioShadowState();
    const root = new Group();
    const bottom = new Mesh(new BoxGeometry(0.04, 0.01, 0.08));
    bottom.rotation.x = Math.PI / 2;
    bottom.position.y = -0.055;
    root.add(bottom);
    root.updateMatrixWorld();
    expect(shadows.update(root).floorY).toBeLessThan(-0.095);
    expect(shadows.update(root).floorY).toBeGreaterThan(-0.096);
    bottom.visible = false;
    expect(shadows.update(root).floorY).toBeCloseTo(-0.044, 5);
  });

  it('reuses the studio shadow across camera motion and invalidates it on scene edits', () => {
    const shadows = new StudioShadowState();
    // The receiving floor needs a depth texture even before the first GLB.
    expect(shadows.update(new Group()).changed).toBe(true);
    expect(shadows.update(new Group()).changed).toBe(false);
    const one = new Mesh(new BoxGeometry(0.02, 0.01, 0.03));
    const two = one.clone();
    const root = new Group().add(one, two);
    expect(shadows.update(root).changed).toBe(true);
    expect(shadows.update(root).changed).toBe(false);
    one.visible = false;
    expect(shadows.update(root).changed).toBe(true);
    one.visible = true;
    two.visible = false;
    expect(shadows.update(root).changed).toBe(true);
    expect(shadows.update(root).changed).toBe(false);
    one.position.set(0.01, 0, 0);
    root.updateMatrixWorld();
    expect(shadows.update(root).changed).toBe(true);
    expect(shadows.update(root).changed).toBe(false);
    const plane = new Plane();
    expect(shadows.update(root, plane).changed).toBe(true);
    expect(shadows.update(root, plane).changed).toBe(false);
    plane.constant = 0.01;
    expect(shadows.update(root, plane).changed).toBe(true);
    expect(shadows.update(root).changed).toBe(true);
  });

  it('clips occlusion and outline masks with the same live plane as the assembly', () => {
    const scene = new Scene();
    const camera = new PerspectiveCamera();
    const ao = new GTAOPass(scene, camera, 2, 2);
    const outline = new OutlinePass(new Vector2(2, 2), scene, camera);
    const plane = new Plane();
    const materials = [ao.normalMaterial, outline.depthMaterial, outline.prepareMaskMaterial];
    setPostprocessingCutaway(ao, outline, plane);
    plane.constant = -0.03;
    materials.forEach((material) => expect(material.clippingPlanes?.[0]).toBe(plane));
    expect(outline.prepareMaskMaterial.clipping).toBe(true);
    expect(outline.prepareMaskMaterial.fragmentShader).toContain('#include <clipping_planes_fragment>');
    setPostprocessingCutaway(ao, outline, null);
    materials.forEach((material) => expect(material.clippingPlanes).toBeNull());
    ao.dispose();
    outline.dispose();
  });

  it('illuminates the fallback room at a scale comparable to the Cycles studio HDR', () => {
    const room = createStudioFallbackRoom();
    const bulb = room.children.find((object) => object instanceof PointLight);
    const panels = room.children.filter((object) =>
      object instanceof Mesh && object.material instanceof MeshLambertMaterial);
    expect(bulb?.intensity).toBeGreaterThan(9000);
    expect(panels).toHaveLength(6);
    panels.forEach((panel) => {
      expect(((panel as Mesh).material as MeshLambertMaterial).emissiveIntensity).toBeGreaterThan(250);
    });
    room.dispose();
  });

  it('limits multisampling to supported HDR buffers within the high-quality memory budget', () => {
    expect(chooseStudioSamples('high', 1360, 864, [8, 4, 2, 1])).toBe(4);
    expect(chooseStudioSamples('high', 1360, 864, [2, 1])).toBe(2);
    expect(chooseStudioSamples('high', 1360, 864, [])).toBe(0);
    expect(chooseStudioSamples('high', 1360, 864, [1])).toBe(0);
    expect(chooseStudioSamples('low', 880, 684, [8, 4, 2])).toBe(0);
    expect(chooseStudioSamples('high', 3840, 2160, [8, 4, 2])).toBe(0);
  });

  it('maps the Blender panorama softboxes to the Y-up studio lights', () => {
    const scene = new Scene();
    alignStudioPanorama(scene);
    // Sampled centers of the key, fill and rim in the bundled Radiance HDR.
    const lights = [
      { source: [-0.51, -0.66, -0.54], expected: [-0.19, 0.178, 0.23] },
      { source: [-0.26, -0.53, 0.81], expected: [0.22, 0.073, 0.14] },
      { source: [-0.63, 0.78, 0], expected: [0, 0.168, -0.22] },
    ];
    for (const { source, expected } of lights) {
      const direction = new Vector3(...source).normalize().applyEuler(scene.environmentRotation);
      expect(direction.dot(new Vector3(...expected).normalize())).toBeGreaterThan(0.999);
    }
    expect(scene.backgroundRotation.toArray().slice(0, 3)).toEqual([0, 0, 0]);
  });

  it('keeps neutral RoomEnvironment active when optional HDR loading fails', async () => {
    const fallback = vi.fn();
    const apply = vi.fn();

    await expect(loadEnvironmentWithFallback(
      async () => { throw new Error('missing HDR'); },
      apply,
      fallback,
    )).resolves.toBeUndefined();

    expect(apply).not.toHaveBeenCalled();
    expect(fallback).toHaveBeenCalledWith('missing HDR');
  });

  it('applies and disposes an HDR source without invoking fallback', async () => {
    const source = new Texture();
    const dispose = vi.spyOn(source, 'dispose');
    const scene = new Scene();
    const apply = vi.fn(() => { scene.userData.environment = 'hdr'; });
    const fallback = vi.fn();

    await loadEnvironmentWithFallback(async () => source, apply, fallback);

    expect(apply).toHaveBeenCalledWith(source);
    expect(dispose).toHaveBeenCalledOnce();
    expect(scene.userData.environment).toBe('hdr');
    expect(fallback).not.toHaveBeenCalled();
  });

  it('counts rendered triangles and unique decoded texture bytes', () => {
    const scene = new Scene();
    const texture = new Texture({ width: 10, height: 5 });
    const material = new MeshStandardMaterial({ map: texture });
    scene.add(
      new Mesh(new BoxGeometry(1, 1, 1), material),
      new Mesh(new BoxGeometry(1, 1, 1), new MeshStandardMaterial({ map: texture.clone() })),
    );

    expect(collectSceneMetrics(scene)).toEqual({
      triangles: 24,
      textureBytes: 200,
      textureBytesUnavailableReason: null,
    });
  });
});
