import {
  AmbientLight,
  DirectionalLight,
  DataTexture,
  LinearFilter,
  SRGBColorSpace,
  Group,
  Light,
  Mesh,
  Object3D,
  Scene,
  ShadowMaterial,
} from 'three';

import { VisibilityController } from './visibilityController';

export type LightingPreset = 'studio' | 'dark' | 'inspection';
export const STUDIO_ENVIRONMENT_INTENSITY = 0.029;

export function createStudioSweep(mode: 'studio' | 'dark'): DataTexture {
  const size = 128;
  const data = new Uint8Array(size * size * 4);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const dx = x / size - 0.52;
      const dy = y / size - 0.42;
      const light = Math.exp(-2.7 * (dx * dx + 1.2 * dy * dy));
      const tone = mode === 'dark' ? 22 + 71 * light : 169 + 55 * light + dx * 24 + dy * 15;
      const tint = mode === 'dark' ? 7 : 4;
      const offset = (y * size + x) * 4;
      data[offset] = tone;
      data[offset + 1] = tone + tint;
      data[offset + 2] = tone + 2 * tint;
      data[offset + 3] = 255;
    }
  }
  const texture = new DataTexture(data, size, size);
  texture.colorSpace = SRGBColorSpace;
  texture.magFilter = texture.minFilter = LinearFilter;
  texture.needsUpdate = true;
  return texture;
}

export interface ExposureRenderer {
  toneMappingExposure: number;
}

interface ObjectVisibilitySnapshot {
  object: Object3D;
  visible: boolean;
}

interface ShadowOpacitySnapshot {
  material: ShadowMaterial;
  opacity: number;
}

export function createStudioKey(): DirectionalLight {
  const key = new DirectionalLight(0xfffaf3, 2.25);
  key.position.set(-0.19, 0.28, 0.23);
  key.castShadow = true;
  const shadow = key.shadow;
  shadow.mapSize.set(2048, 2048);
  // The camera is only 13 cm wide. Three's 10 m default frustum would give
  // the entire body fewer than 30 shadow texels, even at high quality.
  Object.assign(shadow.camera, {
    left: -0.19, right: 0.19, top: 0.19, bottom: -0.19, near: 0.04, far: 0.85,
  });
  shadow.camera.updateProjectionMatrix();
  shadow.bias = -0.00006;
  shadow.normalBias = 0.00014;
  shadow.radius = 3.5;
  return key;
}

export class LightingController {
  private readonly originalExposure: number;
  private readonly originalBackground: Scene['background'];
  private readonly dark = createStudioSweep('dark');
  private readonly originalEnvironmentIntensity: number;
  private readonly replacedLights: ObjectVisibilitySnapshot[];
  private readonly shadowMaterials: ShadowOpacitySnapshot[] = [];
  private readonly rig = new Group();
  private readonly ambient = new AmbientLight(0xe2edfa);
  private readonly key = createStudioKey();
  private readonly fill = new DirectionalLight(0xe4efff);
  private readonly rim = new DirectionalLight(0xcfdeff);
  private currentPreset: LightingPreset = 'studio';
  private qualityEnvironmentIntensity = 1;
  private disposed = false;

  constructor(
    private readonly renderer: ExposureRenderer,
    private readonly scene: Scene,
    private readonly visibility: VisibilityController,
  ) {
    this.originalBackground = scene.background;
    this.originalExposure = renderer.toneMappingExposure;
    this.originalEnvironmentIntensity = scene.environmentIntensity;
    this.replacedLights = scene.children
      .filter((object) => object.userData.ownedByLightingController !== true && object.type.endsWith('Light'))
      .map((object) => ({ object, visible: object.visible }));
    this.replacedLights.forEach(({ object }) => { object.visible = false; });

    this.rig.name = 'Z50II_LIGHTING_RIG';
    this.rig.userData.ownedByLightingController = true;
    this.ambient.name = 'Z50II_STUDIO_AMBIENT';
    this.key.name = 'Z50II_STUDIO_KEY';
    this.fill.name = 'Z50II_STUDIO_FILL';
    this.rim.name = 'Z50II_STUDIO_RIM';
    this.fill.position.set(0.22, 0.105, 0.14);
    this.rim.position.set(0.04, 0.2, -0.22);
    this.rig.add(this.ambient, this.key, this.fill, this.rim);
    scene.add(this.rig);

    scene.traverse((object) => {
      if (!(object instanceof Mesh) || object.name !== 'TECHNICAL_SHADOW_FLOOR') return;
      const candidates = Array.isArray(object.material) ? object.material : [object.material];
      for (const material of candidates) {
        if (material instanceof ShadowMaterial) {
          this.shadowMaterials.push({ material, opacity: material.opacity });
        }
      }
    });
    this.applyPreset();
  }

  get preset(): LightingPreset {
    return this.currentPreset;
  }

  setPreset(preset: LightingPreset): void {
    if (this.disposed || this.currentPreset === preset) return;
    this.currentPreset = preset;
    this.applyPreset();
  }

  setQualityEnvironmentIntensity(intensity: number): void {
    if (this.disposed) return;
    const normalized = Math.max(0, intensity);
    if (this.qualityEnvironmentIntensity === normalized) return;
    this.qualityEnvironmentIntensity = normalized;
    this.applyPreset();
  }

  refresh(): void {
    if (!this.disposed) this.visibility.refresh();
  }

  dispose(): void {
    if (this.disposed) return;
    this.visibility.setInspectionMode(false);
    this.renderer.toneMappingExposure = this.originalExposure;
    this.scene.environmentIntensity = this.originalEnvironmentIntensity;
    this.scene.background = this.originalBackground;
    this.dark.dispose();
    this.shadowMaterials.forEach(({ material, opacity }) => { material.opacity = opacity; });
    this.replacedLights.forEach(({ object, visible }) => { object.visible = visible; });
    this.scene.remove(this.rig);
    this.rig.traverse((object) => {
      if (object instanceof Light) object.dispose();
    });
    this.disposed = true;
  }

  private applyPreset(): void {
    const inspection = this.currentPreset === 'inspection';
    this.scene.background = this.currentPreset === 'dark' ? this.dark : this.originalBackground;
    this.renderer.toneMappingExposure = inspection
      ? Math.min(0.8, this.originalExposure * 1.2)
      : this.originalExposure;
    this.scene.environmentIntensity = (inspection ? 0.018 : STUDIO_ENVIRONMENT_INTENSITY)
      * this.qualityEnvironmentIntensity;
    this.ambient.intensity = inspection ? 2.4 : 0.16;
    this.key.intensity = inspection ? 1.5 : 2.12;
    this.fill.intensity = inspection ? 1.45 : 0.60;
    this.rim.intensity = inspection ? 1.3 : 2.75;
    this.shadowMaterials.forEach(({ material, opacity }) => {
      material.opacity = inspection ? Math.min(opacity, 0.16) : opacity;
    });
    this.visibility.setInspectionMode(inspection);
  }
}
