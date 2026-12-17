import {
  AgXToneMapping,
  AmbientLight,
  Box3,
  DirectionalLight,
  Float32BufferAttribute,
  Group,
  Mesh,
  MeshLambertMaterial,
  Material,
  type Matrix4,
  Object3D,
  PCFShadowMap,
  PerspectiveCamera,
  type Plane,
  PlaneGeometry,
  PointLight,
  PMREMGenerator,
  MeshPhysicalMaterial,
  MeshStandardMaterial,
  Scene,
  ShadowMaterial,
  SRGBColorSpace,
  Texture,
  Vector2,
  Vector3,
  WebGLRenderer,
  WebGLRenderTarget,
} from 'three';
import { batchRigidDetails } from './batchDetails';
import { assetUrl } from './assetUrl';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { HDRLoader } from 'three/examples/jsm/loaders/HDRLoader.js';
import { EffectComposer } from 'three/examples/jsm/postprocessing/EffectComposer.js';
import { FXAAPass } from 'three/examples/jsm/postprocessing/FXAAPass.js';
import { GTAOPass } from 'three/examples/jsm/postprocessing/GTAOPass.js';
import { OutlinePass } from 'three/examples/jsm/postprocessing/OutlinePass.js';
import { sampleCount, sampleProjection, StudioOutputPass } from './stillSampling';
import { RenderPass } from 'three/examples/jsm/postprocessing/RenderPass.js';

import type { LoadedModule } from './moduleLoader';
import { ASSEMBLED_VIEW, frameAssembly } from './cameraPresetTween';
import { createStudioKey, createStudioSweep, STUDIO_ENVIRONMENT_INTENSITY } from './lightingController';
import { disposeObjectTree } from './disposeObjectTree';
import { ModuleMountRegistry } from './moduleMountRegistry';
import {
  QUALITY_PROFILES,
  type QualityProfile,
} from './qualityController';

export const WEBGL_COMPATIBILITY_MESSAGE =
  '当前设备无法创建 WebGL2 三维视图。请使用支持硬件加速的桌面版 Chrome 或桌面版 Edge。';

export class WebGLCompatibilityError extends Error {
  constructor() {
    super(WEBGL_COMPATIBILITY_MESSAGE);
    this.name = 'WebGLCompatibilityError';
  }
}

export function createWebGLCompatibilityMessage(): HTMLElement {
  const message = document.createElement('section');
  message.className = 'webgl-compatibility';
  message.dataset.testid = 'webgl-compatibility';
  message.setAttribute('role', 'alert');
  const title = document.createElement('h2');
  title.textContent = '无法启动三维视图';
  const detail = document.createElement('p');
  detail.textContent = WEBGL_COMPATIBILITY_MESSAGE;
  message.append(title, detail);
  return message;
}

export async function loadEnvironmentWithFallback(
  load: () => Promise<import('three').Texture>,
  apply: (texture: import('three').Texture) => void,
  fallback: (reason: string) => void,
): Promise<void> {
  try {
    const sourceTexture = await load();
    try {
      apply(sourceTexture);
    } finally {
      sourceTexture.dispose();
    }
  } catch (error) {
    fallback(error instanceof Error ? error.message : String(error));
  }
}

export interface SceneMetrics {
  readonly triangles: number;
  readonly textureBytes: number | null;
  readonly textureBytesUnavailableReason: string | null;
}

export function collectSceneMetrics(scene: Object3D): SceneMetrics {
  let triangles = 0;
  const textures = new Map<Texture['source'], Texture>();
  scene.traverse((object) => {
    if (!(object instanceof Mesh)) return;
    const indexCount = object.geometry.index?.count;
    const positionCount = object.geometry.getAttribute('position')?.count ?? 0;
    triangles += Math.floor((indexCount ?? positionCount) / 3);
    const assignments: Material[] = Array.isArray(object.material)
      ? object.material
      : [object.material];
    for (const material of assignments) {
      for (const value of Object.values(material)) {
        if (value instanceof Texture) textures.set(value.source, value);
      }
    }
  });

  let textureBytes = 0;
  const unavailable: string[] = [];
  for (const texture of textures.values()) {
    const image = texture.image as {
      width?: number;
      height?: number;
      data?: { byteLength?: number };
    } | null | undefined;
    const byteLength = image?.data?.byteLength;
    if (typeof byteLength === 'number') {
      textureBytes += byteLength;
      continue;
    }
    if (typeof image?.width === 'number' && typeof image.height === 'number') {
      textureBytes += image.width * image.height * 4;
      continue;
    }
    unavailable.push(texture.name || texture.uuid);
  }
  return {
    triangles,
    textureBytes: unavailable.length === 0 ? textureBytes : null,
    textureBytesUnavailableReason: unavailable.length === 0
      ? null
      : `Decoded dimensions unavailable for ${unavailable.length} texture(s)`,
  };
}

export function alignStudioPanorama(scene: Scene): void {
  // The Cycles panorama looks down Blender -Z. In Three's equirectangular
  // convention its directions map to (z, -x, -y) in the glTF Y-up scene.
  scene.environmentRotation.set(-Math.PI / 2, Math.PI / 2, 0);
}

export function createStudioFallbackRoom(): RoomEnvironment {
  // Match the brighter studio panorama at the same scene exposure, including
  // when changing lighting or quality after an offline HDR load failure.
  const room = new RoomEnvironment();
  room.traverse((object) => {
    if (object instanceof PointLight) object.intensity *= 18;
    if (object instanceof Mesh && object.material instanceof MeshLambertMaterial) {
      object.material.emissiveIntensity *= 18;
    }
  });
  return room;
}

/** The studio key is fixed. Only changes to rigid parts or the cut plane need
 * a fresh shadow map. Track visibility while computing the contact floor. */
export class StudioShadowState {
  private readonly bounds = new Box3();
  private readonly parts = new WeakMap<Mesh, { matrix: Matrix4; bottom: number; radius: number; frame: number }>();
  private plane: Plane | null = null;
  private frame = 0;
  // The shadow receiver needs a depth texture on the first empty frame.
  private count = -1;

  update(root: Object3D, plane: Plane | null = null): { floorY: number; changed: boolean; span: number } {
    const frame = ++this.frame;
    let changed = plane ? !this.plane?.equals(plane) : this.plane !== null;
    if (changed) this.plane = plane?.clone() ?? null;
    let bottom = Infinity;
    let radius = 0;
    let count = 0;
    root.traverseVisible((object) => {
      if (!(object instanceof Mesh)) return;
      const { geometry, matrixWorld } = object;
      if (!geometry.boundingBox) geometry.computeBoundingBox();
      if (!geometry.boundingBox) return;
      count++;
      let part = this.parts.get(object);
      if (!part) {
        part = { matrix: matrixWorld.clone(), bottom: Infinity, radius: 0, frame: 0 };
        this.parts.set(object, part);
      }
      if (!part.frame || !part.matrix.equals(matrixWorld)) {
        part.matrix.copy(matrixWorld);
        this.bounds.copy(geometry.boundingBox).applyMatrix4(matrixWorld);
        const { min, max } = this.bounds;
        part.bottom = min.y;
        part.radius = Math.hypot(
          Math.max(-min.x, max.x), Math.max(-min.y, max.y), Math.max(-min.z, max.z),
        );
        changed = true;
      }
      if (part.frame !== frame - 1) changed = true;
      part.frame = frame;
      bottom = Math.min(bottom, part.bottom);
      radius = Math.max(radius, part.radius);
    });
    if (this.count !== count) changed = true;
    this.count = count;
    const span = Math.max(0.19, Math.ceil((radius + 0.012) * 100) / 100);
    return { floorY: Number.isFinite(bottom) ? bottom - 0.0005 : -0.044, changed, span };
  }
}

export function setPostprocessingCutaway(
  ao: GTAOPass,
  outline: OutlinePass,
  plane: Plane | null,
): void {
  // OutlinePass substitutes a custom shader for the selected part. It needs
  // the same clipping chunks as the built-in normal and depth materials.
  const mask = outline.prepareMaskMaterial;
  if (!mask.clipping) {
    mask.clipping = true;
    mask.vertexShader = '#include <clipping_planes_pars_vertex>\n' + mask.vertexShader.replace(
      '#include <project_vertex>', '#include <project_vertex>\n#include <clipping_planes_vertex>',
    );
    mask.fragmentShader = '#include <clipping_planes_pars_fragment>\n' + mask.fragmentShader.replace(
      'void main() {', 'void main() {\n#include <clipping_planes_fragment>',
    );
  }
  const planes = plane ? [plane] : null;
  for (const material of [ao.normalMaterial, outline.depthMaterial, mask]) {
    material.clippingPlanes = planes;
    material.needsUpdate = true;
  }
}

export function chooseStudioSamples(
  quality: QualityProfile['quality'],
  width: number,
  height: number,
  supported: readonly number[],
): number {
  if (quality !== 'high') return 0;
  // Two full-size HDR + depth targets require 24 bytes per MSAA sample.
  // Keep their multisample buffers within 144 MiB, including on HiDPI.
  const budget = 144 * 1024 * 1024;
  return [4, 2].find((count) =>
    supported.includes(count) && width * height * count * 24 <= budget,
  ) ?? 0;
}

function calibrateMountRing(mesh: Mesh): void {
  const { material, geometry } = mesh;
  if (mesh.userData.partId !== 'Z50II-03-001'
    || !(material instanceof MeshPhysicalMaterial)
    || material.userData.materialRole !== 'mount_metal'
    || material.anisotropy > 0 || geometry.hasAttribute('tangent')) return;

  // The bore is centered in the mesh's XY plane. The turned grooves run
  // around it, spreading reflected light across the grooves (radially).
  const position = geometry.getAttribute('position');
  const normal = geometry.getAttribute('normal');
  if (!position || !normal) return;
  const tangents = new Float32Array(position.count * 4);
  const tangent = new Vector3();
  const surface = new Vector3();
  for (let i = 0; i < position.count; i++) {
    surface.fromBufferAttribute(normal, i);
    tangent.set(-position.getY(i), position.getX(i), 0).projectOnPlane(surface).normalize();
    if (!tangent.lengthSq()) return;
    tangent.toArray(tangents, i * 4);
    tangents[i * 4 + 3] = 1;
  }
  geometry.setAttribute('tangent', new Float32BufferAttribute(tangents, 4));
  // The GLB can share this steel with screws that have no brushing.
  const flange = material.clone();
  flange.roughness = Math.max(flange.roughness, 0.29);
  flange.anisotropy = 0.48;
  flange.anisotropyRotation = Math.PI / 2;
  mesh.material = flange;
}

export function calibrateInspectionMaterials(root: Object3D, maxAnisotropy = 1): void {
  const calibrated = new Set<MeshStandardMaterial>();
  const anisotropy = Math.min(4, maxAnisotropy);
  root.traverse((object) => {
    if (!(object instanceof Mesh)) return;
    calibrateMountRing(object);
    const materials = Array.isArray(object.material) ? object.material : [object.material];
    for (const material of materials) {
      if (!(material instanceof MeshStandardMaterial) || calibrated.has(material)) continue;
      calibrated.add(material);
      for (const map of [material.map, material.normalMap, material.emissiveMap]) {
        if (!map || map.anisotropy >= anisotropy) continue;
        map.anisotropy = anisotropy;
        map.needsUpdate = true;
      }
      const role = typeof material.userData.materialRole === 'string'
        ? material.userData.materialRole
        : material.name;
      // These thin covers sit on opaque backing. Keep surface reflections
      // while avoiding a second scene render for volumetric refraction.
      if ((role === 'display_glass' || role === 'flash_diffuser')
        && material instanceof MeshPhysicalMaterial) {
        material.transmission = 0;
        continue;
      }
      if (role !== 'sensor_glass' && !role.toLowerCase().includes('dx sensor')) continue;
      // Use the exported tint. Reflections from the cover change with viewing
      // angle, so the coating should never be baked into its base-color map.
      material.roughness = Math.max(material.roughness, 0.13);
      if (material instanceof MeshPhysicalMaterial) {
        material.clearcoat = 0.22;
        material.clearcoatRoughness = 0.14;
        material.transmission = 0;
        material.iridescence = 0.42;
        material.iridescenceIOR = 1.34;
        material.iridescenceThicknessRange = [300, 420];
      }
      material.needsUpdate = true;
    }
  });
}

export interface Viewer {
  readonly renderer: WebGLRenderer;
  readonly scene: Scene;
  readonly camera: PerspectiveCamera;
  readonly controls: OrbitControls;
  readonly composer: EffectComposer;
  readonly outlinePass: OutlinePass;
  readonly assemblyRoot: Group;
  readonly partIndex: Map<string, Object3D>;
  readonly environmentReady: Promise<void>;
  readonly quality: import('../domain/manifest').QualityLevel;
  addModule(module: LoadedModule): void;
  removeModule(moduleId: string): void;
  fitAssembly?(view?: 'current' | 'assembled'): void;
  setCutawayPlane?(plane: Plane | null): void;
  resize(): void;
  render(): void;
  invalidate?(partsMoving?: boolean): void;
  setQualityProfile(profile: QualityProfile): void;
  onFrame(listener: (frameTimeMs: number, cameraMoving: boolean, now: number) => void): () => void;
  getPerformanceMetrics(): SceneMetrics;
  dispose(): void;
}

export function createViewer(container: HTMLElement): Viewer {
  const canvas = document.createElement('canvas');
  canvas.className = 'viewer-canvas';
  container.append(canvas);
  const failWebGLInitialization = (): never => {
    const message = createWebGLCompatibilityMessage();
    if (canvas.isConnected) canvas.replaceWith(message);
    else container.replaceChildren(message);
    throw new WebGLCompatibilityError();
  };

  let renderer!: WebGLRenderer;
  try {
    const context = canvas.getContext('webgl2', {
      alpha: false,
      antialias: false,
      depth: true,
      powerPreference: 'high-performance',
    });
    if (!context) failWebGLInitialization();
    renderer = new WebGLRenderer({
      canvas,
      context: context as unknown as WebGLRenderingContext,
      antialias: false,
      alpha: false,
    });
  } catch (error) {
    if (error instanceof WebGLCompatibilityError) throw error;
    failWebGLInitialization();
  }
  renderer.outputColorSpace = SRGBColorSpace;
  renderer.toneMapping = AgXToneMapping;
  renderer.toneMappingExposure = 0.74;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = PCFShadowMap;
  renderer.shadowMap.autoUpdate = false;
  renderer.domElement.setAttribute('aria-label', 'Nikon Z50II 三维结构视图');

  const scene = new Scene();
  const background = createStudioSweep('studio');
  scene.background = background;
  scene.environmentIntensity = STUDIO_ENVIRONMENT_INTENSITY;

  const camera = new PerspectiveCamera(24, 1, 0.002, 10);
  camera.position.set(...ASSEMBLED_VIEW).setLength(0.36);
  camera.lookAt(0, 0, 0);

  const controls = new OrbitControls(camera, renderer.domElement);
  controls.enableDamping = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  controls.dampingFactor = 0.065;
  controls.minDistance = 0.025;
  controls.maxDistance = 3;
  controls.target.set(0, 0, 0);

  const assemblyRoot = new Group();
  assemblyRoot.name = 'Z50II_ASSEMBLY';
  scene.add(assemblyRoot);

  const keyLight = createStudioKey();
  scene.add(keyLight, new AmbientLight(0x7890aa, 0.06));

  const floor = new Mesh(
    new PlaneGeometry(1.55, 1.55),
    new ShadowMaterial({ color: 0x05080b, opacity: 0.24, depthWrite: false }),
  );
  // A broad key gives the floor a soft penumbra. Keep the original narrow
  // PCF kernel on the model so the relief on the dials remains readable.
  // Distances below are projected into the orthographic key's UV space.
  const floorRadius = { value: 0.009 / 0.38 };
  const floorPhase = { value: 0 };
  floor.material.onBeforeCompile = (shader) => {
    shader.uniforms.floorRadius = floorRadius;
    shader.uniforms.floorPhase = floorPhase;
    shader.fragmentShader = shader.fragmentShader.replace(
      '#include <shadowmask_pars_fragment>', `
        #include <shadowmask_pars_fragment>
        uniform float floorRadius;
        uniform float floorPhase;
        float studioShadow() {
          #if defined(SHADOWMAP_TYPE_PCF) && NUM_DIR_LIGHT_SHADOWS == 1
            vec4 shadow = vDirectionalShadowCoord[0];
            vec3 uv = shadow.xyz / shadow.w;
            if (any(lessThan(uv, vec3(0.))) || any(greaterThan(uv, vec3(1.)))) return 1.;
            uv.z += directionalLightShadows[0].shadowBias;
            float phi = interleavedGradientNoise(gl_FragCoord.xy) * PI2 + floorPhase;
            float sum = 0.;
            for (int j = 0; j < 16; j++) {
              vec2 ray = vogelDiskSample(j, 16, phi);
              vec2 tap = uv.xy + ray * (floorRadius * length(ray));
              sum += texture(directionalShadowMap[0], vec3(tap, uv.z));
            }
            return sum * (1. / 16.);
          #else
            return getShadowMask();
          #endif
        }
      `,
    ).replace('1.0 - getShadowMask()', '1.0 - studioShadow()');
  };
  floor.name = 'TECHNICAL_SHADOW_FLOOR';
  floor.rotation.x = -Math.PI / 2;
  floor.position.y = -0.044;
  floor.receiveShadow = true;
  scene.add(floor);
  const shadows = new StudioShadowState();
  let cutawayPlane: Plane | null = null;
  // World matrices are current here. Only update on the main render pass,
  // since the outline pass temporarily hides unselected parts.
  scene.onBeforeRender = () => {
    if (scene.overrideMaterial) return;
    const { floorY, changed, span } = shadows.update(assemblyRoot, cutawayPlane);
    if (changed) {
      floorRadius.value = 0.009 / 0.38 + Math.min(0.030, (span - 0.19) * 0.23);
      renderer.shadowMap.needsUpdate = true;
      const key = scene.getObjectByName('Z50II_STUDIO_KEY') ?? keyLight;
      if (key instanceof DirectionalLight && key.shadow.camera.right !== span) {
        const lens = key.shadow.camera;
        Object.assign(lens, { left: -span, right: span, top: span, bottom: -span });
        lens.updateProjectionMatrix();
      }
    }
    if (floor.position.y === floorY) return;
    floor.position.y = floorY;
    floor.updateMatrixWorld();
  };

  const composer = new EffectComposer(renderer);
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const hdrSamples = Array.from(
    gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES) as Int32Array ?? [],
  );
  const renderPass = new RenderPass(scene, camera);
  const gtaoPass = new GTAOPass(scene, camera, 1, 1);
  // AO distances are in meters. Resolve recessed controls and seams without
  // treating the whole 13 cm camera as a single occluder.
  gtaoPass.updateGtaoMaterial({
    radius: 0.009, thickness: 0.014, distanceExponent: 1.55, scale: 1.3,
  });
  gtaoPass.updatePdMaterial({ radius: 4, depthPhi: 0.003 });
  const outlinePass = new OutlinePass(new Vector2(1, 1), scene, camera);
  outlinePass.visibleEdgeColor.set(0x35d8ff);
  outlinePass.hiddenEdgeColor.set(0x0c7694);
  outlinePass.edgeStrength = 3.2;
  outlinePass.edgeThickness = 1.1;
  outlinePass.selectedObjects = [];
  composer.addPass(renderPass);
  composer.addPass(gtaoPass);
  composer.addPass(outlinePass);
  // Composer render targets remain scene-linear. Convert exactly once before
  // FXAA, which measures local contrast in the final display color space.
  const outputPass = new StudioOutputPass();
  const fxaaPass = new FXAAPass();
  composer.addPass(outputPass);
  composer.addPass(fxaaPass);

  const pmremGenerator = new PMREMGenerator(renderer);
  pmremGenerator.compileEquirectangularShader();
  const roomEnvironment = createStudioFallbackRoom();
  let environmentTarget: WebGLRenderTarget | null =
    pmremGenerator.fromScene(roomEnvironment, 0.04);
  roomEnvironment.dispose();
  scene.environment = environmentTarget.texture;

  const moduleRegistry = new ModuleMountRegistry(assemblyRoot);
  const partIndex = moduleRegistry.partIndex;
  let disposed = false;
  let quality = QUALITY_PROFILES.high.quality;
  let pixelRatioCap = QUALITY_PROFILES.high.pixelRatioCap;
  let cameraMovedSinceRender = false;
  let previousRenderAt: number | null = null;
  let dirty = true;
  let transformsChanged = false;
  let settleAt = 0;
  let nextStillSample = 0;
  const invalidate = (partsMoving = false): void => {
    dirty = true;
    transformsChanged ||= partsMoving;
  };
  const frameListeners = new Set<(
    frameTimeMs: number,
    cameraMoving: boolean,
    now: number,
  ) => void>();
  const markMoving = (): void => {
    cameraMovedSinceRender = true;
  };
  controls.addEventListener('change', markMoving);

  const publicBaseUrl = new URL(import.meta.env.BASE_URL, document.baseURI);
  const environmentUrl = new URL(
    'assets/environment/studio-neutral-1k.hdr',
    publicBaseUrl,
  ).toString();
  const environmentReady = loadEnvironmentWithFallback(
    () => new HDRLoader().loadAsync(assetUrl(environmentUrl)),
    (sourceTexture) => {
      if (disposed) {
        return;
      }
      const nextTarget = pmremGenerator.fromEquirectangular(sourceTexture);
      environmentTarget?.dispose();
      environmentTarget = nextTarget;
      scene.environment = nextTarget.texture;
      alignStudioPanorama(scene);
      invalidate();
      renderer.domElement.dataset.environment = 'hdr';
    },
    (reason) => {
      // The generated neutral room remains active when the optional HDR is unavailable.
      renderer.domElement.dataset.environment = 'room';
      renderer.domElement.dataset.environmentError = reason;
      renderer.domElement.dataset.environmentFailedUrl = environmentUrl;
    },
  );

  const fitAssembly = (view: 'current' | 'assembled' = 'current'): void => {
    if (disposed) return;
    if (view === 'assembled') camera.position.set(...ASSEMBLED_VIEW).add(controls.target);
    frameAssembly(camera, controls, assemblyRoot);
    invalidate();
  };

  const resize = (): void => {
    if (disposed) return;
    const width = Math.max(1, container.clientWidth);
    const height = Math.max(1, container.clientHeight);
    const pixelRatio = Math.min(window.devicePixelRatio || 1, pixelRatioCap);
    const samples = chooseStudioSamples(quality, width * pixelRatio, height * pixelRatio, hdrSamples);
    for (const target of [composer.renderTarget1, composer.renderTarget2]) {
      if (target.samples === samples) continue;
      target.dispose();
      target.samples = samples;
    }
    fxaaPass.enabled = samples === 0;
    renderer.setPixelRatio(pixelRatio);
    renderer.setSize(width, height, false);
    composer.setPixelRatio(pixelRatio);
    composer.setSize(width, height);
    const previousAspect = camera.aspect;
    camera.aspect = width / height;
    camera.updateProjectionMatrix();
    if (previousAspect !== camera.aspect) {
      frameAssembly(camera, controls, assemblyRoot, previousAspect);
    }
    outlinePass.resolution.set(width * pixelRatio, height * pixelRatio);
    invalidate();
  };

  const resizeObserver =
    typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(resize);
  if (resizeObserver) resizeObserver.observe(container);
  else window.addEventListener('resize', resize);
  resize();

  const drawFrame = (): void => {
    if (disposed) return;
    const now = performance.now();
    const frameTime = previousRenderAt === null ? 0 : now - previousRenderAt;
    previousRenderAt = now;
    controls.update();
    const moving = cameraMovedSinceRender || transformsChanged;
    cameraMovedSinceRender = false;
    transformsChanged = false;
    if (moving) settleAt = now + 86;
    if (dirty || moving) nextStillSample = 0;
    if (!dirty && !moving && !nextStillSample && (!settleAt || now < settleAt)) return;
    dirty = false;
    if (now >= settleAt) settleAt = 0;
    // Keep the original meshes, PBR, MSAA and live shadows throughout the
    // gesture. Recompute contact occlusion when the camera and parts stop.
    gtaoPass.enabled = !settleAt && QUALITY_PROFILES[quality].aoEnabled;
    const { width, height } = composer.readBuffer;
    const samples = !settleAt && assemblyRoot.visible && partIndex.size
      ? sampleCount(quality, width, height) : 0;
    // One subpixel per idle frame. Motion or any change to the camera,
    // scene, lighting, section plane or selection discards the old pose.
    const index = nextStillSample;
    outputPass.sample = samples ? index : -1;
    floorPhase.value = index * 1.721;
    sampleProjection(camera, width, height, index, () => composer.render());
    nextStillSample = index + 1 < samples ? index + 1 : 0;
    if (frameTime > 0 && index === 0) {
      frameListeners.forEach((listener) => listener(frameTime, moving, now));
    }
  };
  const render = (): void => { invalidate(); drawFrame(); };
  renderer.setAnimationLoop(drawFrame);
  canvas.addEventListener('webglcontextrestored', render);

  const setQualityProfile = (profile: QualityProfile): void => {
    quality = profile.quality;
    pixelRatioCap = profile.pixelRatioCap;
    renderer.domElement.dataset.quality = profile.quality;
    gtaoPass.enabled = profile.aoEnabled;
    gtaoPass.blendIntensity = profile.aoIntensity;
    gtaoPass.updateGtaoMaterial({ samples: profile.aoSamples });
    gtaoPass.updatePdMaterial({ samples: Math.max(4, profile.aoSamples / 2) });
    scene.traverse((object) => {
      if (!(object instanceof DirectionalLight) || !object.castShadow) return;
      if (object.shadow.mapSize.width === profile.shadowMapSize
        && object.shadow.mapSize.height === profile.shadowMapSize) return;
      object.shadow.mapSize.set(profile.shadowMapSize, profile.shadowMapSize);
      object.shadow.map?.dispose();
      object.shadow.map = null;
      renderer.shadowMap.needsUpdate = true;
    });
    resize();
  };
  setQualityProfile(QUALITY_PROFILES.high);

  const removeModule = (moduleId: string): void => {
    moduleRegistry.remove(moduleId);
    invalidate();
  };

  const addModule = (module: LoadedModule): void => {
    if (disposed) throw new Error('Cannot add a module to a disposed viewer');
    calibrateInspectionMaterials(module.root, renderer.capabilities.getMaxAnisotropy());
    batchRigidDetails(module.root, module.partIndex);
    moduleRegistry.add(module);
    invalidate();
  };

  const dispose = (): void => {
    if (disposed) return;
    disposed = true;
    renderer.setAnimationLoop(null);
    canvas.removeEventListener('webglcontextrestored', render);
    resizeObserver?.disconnect();
    if (!resizeObserver) window.removeEventListener('resize', resize);
    controls.dispose();
    controls.removeEventListener('change', markMoving);
    frameListeners.clear();
    moduleRegistry.dispose();
    outlinePass.dispose();
    outputPass.dispose();
    fxaaPass.dispose();
    background.dispose();
    keyLight.dispose();
    gtaoPass.dispose();
    composer.dispose();
    environmentTarget?.dispose();
    environmentTarget = null;
    pmremGenerator.dispose();
    disposeObjectTree(floor);
    renderer.dispose();
    renderer.domElement.remove();
  };

  return {
    renderer,
    scene,
    camera,
    controls,
    composer,
    outlinePass,
    assemblyRoot,
    partIndex,
    environmentReady,
    get quality() { return quality; },
    addModule,
    removeModule,
    fitAssembly,
    setCutawayPlane(plane) {
      cutawayPlane = plane;
      setPostprocessingCutaway(gtaoPass, outlinePass, plane);
      invalidate();
    },
    resize,
    render,
    invalidate,
    setQualityProfile,
    onFrame(listener) {
      frameListeners.add(listener);
      return () => { frameListeners.delete(listener); };
    },
    getPerformanceMetrics() { return collectSceneMetrics(assemblyRoot); },
    dispose,
  };
}
