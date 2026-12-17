import {
  AmbientLight,
  DataTexture,
  BoxGeometry,
  DirectionalLight,
  Mesh,
  MeshStandardMaterial,
  PlaneGeometry,
  Scene,
  ShadowMaterial,
} from 'three';
import { describe, expect, it, vi } from 'vitest';

import { LightingController, createStudioSweep } from '../../src/viewer/lightingController';
import { VisibilityController } from '../../src/viewer/visibilityController';

describe('LightingController', () => {
  it('resolves sub-millimeter details on the body and covers displaced assembly parts', () => {
    const scene = new Scene();
    const controller = new LightingController(
      { toneMappingExposure: 0.8 },
      scene,
      new VisibilityController([]),
    );
    const key = scene.getObjectByName('Z50II_STUDIO_KEY') as DirectionalLight;
    const { camera, mapSize } = key.shadow;
    expect(camera.right - camera.left).toBeGreaterThanOrEqual(0.32);
    expect((camera.right - camera.left) / mapSize.width).toBeLessThan(0.00025);
    expect((camera.top - camera.bottom) / mapSize.height).toBeLessThan(0.00025);
    expect(key.shadow.normalBias).toBeGreaterThan(0);
    expect(key.shadow.normalBias).toBeLessThan(0.0005);
    controller.setPreset('inspection');
    expect(scene.getObjectByName('Z50II_STUDIO_KEY')).toBe(key);
    controller.dispose();
  });

  it('switches reversible studio/inspection lighting and material reflection state', () => {
    const scene = new Scene();
    scene.environmentIntensity = 0.42;
    const legacy = new AmbientLight(0xffffff, 0.2);
    scene.add(legacy);
    const floorMaterial = new ShadowMaterial({ opacity: 0.47 });
    const floor = new Mesh(new PlaneGeometry(), floorMaterial);
    floor.name = 'TECHNICAL_SHADOW_FLOOR';
    scene.add(floor);
    const shared = new MeshStandardMaterial({ roughness: 0.3 });
    shared.envMapIntensity = 0.9;
    const first = new Mesh(new BoxGeometry(), shared);
    const second = new Mesh(new BoxGeometry(), shared);
    scene.add(first, second);
    const visibility = new VisibilityController([first, second]);
    const renderer = { toneMappingExposure: 0.65 };

    const controller = new LightingController(renderer, scene, visibility);

    expect(controller.preset).toBe('studio');
    expect(renderer.toneMappingExposure).toBe(0.65);
    const studioEnvironmentIntensity = scene.environmentIntensity;
    expect(legacy.visible).toBe(false);
    expect(scene.getObjectByName('Z50II_STUDIO_KEY')).not.toBeNull();
    expect(scene.getObjectByName('Z50II_STUDIO_FILL')).not.toBeNull();
    expect(scene.getObjectByName('Z50II_STUDIO_RIM')).not.toBeNull();
    expect(first.material).toBe(shared);
    expect(floorMaterial.opacity).toBe(0.47);

    controller.setPreset('inspection');

    expect(controller.preset).toBe('inspection');
    expect(renderer.toneMappingExposure).toBeLessThanOrEqual(0.8);
    expect(renderer.toneMappingExposure).toBeGreaterThan(0.65);
    expect(scene.environmentIntensity).toBeLessThan(studioEnvironmentIntensity);
    expect(floorMaterial.opacity).toBe(0.16);
    expect(first.material).not.toBe(shared);
    expect(second.material).not.toBe(shared);
    expect((first.material as MeshStandardMaterial).envMapIntensity).toBeLessThan(0.9);
    expect(shared.envMapIntensity).toBe(0.9);

    controller.setPreset('studio');

    expect(renderer.toneMappingExposure).toBe(0.65);
    expect(floorMaterial.opacity).toBe(0.47);
    expect(first.material).toBe(shared);
    expect(second.material).toBe(shared);

    controller.dispose();
    expect(renderer.toneMappingExposure).toBe(0.65);
    expect(scene.environmentIntensity).toBe(0.42);
    expect(legacy.visible).toBe(true);
    expect(scene.getObjectByName('Z50II_STUDIO_KEY')).toBeUndefined();
  });

  it('disposes every owned light and the key shadow render targets exactly once', () => {
    const scene = new Scene();
    const visibility = new VisibilityController([]);
    const controller = new LightingController({ toneMappingExposure: 1 }, scene, visibility);
    const directionalLights = [
      'Z50II_STUDIO_KEY',
      'Z50II_STUDIO_FILL',
      'Z50II_STUDIO_RIM',
    ].map((name) => scene.getObjectByName(name) as DirectionalLight);
    const lightDisposals = directionalLights.map(() => vi.fn());
    directionalLights.forEach((light, index) => {
      light.addEventListener('dispose', lightDisposals[index]!);
    });
    const shadowMapDispose = vi.fn();
    const shadowMapPassDispose = vi.fn();
    directionalLights[0]!.shadow.map = {
      dispose: shadowMapDispose,
    } as unknown as NonNullable<typeof directionalLights[0]['shadow']['map']>;
    directionalLights[0]!.shadow.mapPass = {
      dispose: shadowMapPassDispose,
    } as unknown as NonNullable<typeof directionalLights[0]['shadow']['mapPass']>;

    controller.dispose();
    controller.dispose();

    lightDisposals.forEach((dispose) => expect(dispose).toHaveBeenCalledTimes(1));
    expect(shadowMapDispose).toHaveBeenCalledTimes(1);
    expect(shadowMapPassDispose).toHaveBeenCalledTimes(1);
  });

  it('keeps the original neutral sweep and releases the alternate backdrop', () => {
    const scene = new Scene();
    const background = createStudioSweep('studio');
    scene.background = background;
    const visibility = new VisibilityController([]);
    const lighting = new LightingController({ toneMappingExposure: 0.74 }, scene, visibility);
    lighting.setPreset('dark');
    const dark = scene.background as DataTexture;
    const released = vi.fn();
    dark.addEventListener('dispose', released);
    expect(dark).not.toBe(background);
    expect((dark.image.data as Uint8Array)[0]).toBeLessThan((background.image.data as Uint8Array)[0]!);
    lighting.setPreset('inspection');
    expect(scene.background).toBe(background);
    lighting.setPreset('dark');
    expect(scene.background).toBe(dark);
    lighting.dispose();
    expect(scene.background).toBe(background);
    expect(released).toHaveBeenCalledOnce();
  });

  it('composes quality environment scale with the active lighting preset', () => {
    const scene = new Scene();
    const visibility = new VisibilityController([]);
    const controller = new LightingController({ toneMappingExposure: 1 }, scene, visibility);

    const studio = scene.environmentIntensity;
    // The 1k studio HDR includes the full radiance of the source softboxes.
    expect(studio).toBeGreaterThan(0);
    expect(studio).toBeLessThan(0.05);
    controller.setQualityEnvironmentIntensity(0.55);
    expect(scene.environmentIntensity).toBeCloseTo(studio * 0.55, 6);

    controller.setPreset('inspection');
    const lowInspection = scene.environmentIntensity;
    expect(lowInspection).toBeLessThan(studio * 0.55);
    controller.setQualityEnvironmentIntensity(1);
    expect(scene.environmentIntensity).toBeCloseTo(lowInspection / 0.55, 6);

    controller.setPreset('studio');
    expect(scene.environmentIntensity).toBeCloseTo(studio, 6);
    controller.dispose();
  });
});
