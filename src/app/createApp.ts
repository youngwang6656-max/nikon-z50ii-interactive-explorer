import {
  parseManifest,
  HINGE_IDS,
  type AssemblyManifest,
  type HingeId,
  type QualityLevel,
} from '../domain/manifest';
import {
  createAssemblyState,
  resetAssembly as resetAssemblyState,
  setGlobalExplode,
  setPartProgress,
  undoLastMove as undoLastMoveState,
  type AssemblyState,
} from '../domain/assemblyState';
import { GuidedSequence } from '../domain/guidedSequence';
import { mountPartCallouts } from '../ui/partCallouts';
import { mountShutterStudy } from '../ui/shutterStudy';
import { mountAssemblyTree, type AssemblyTreeController } from '../ui/assemblyTree';
import { mountAppShell, type AppShell } from '../ui/appShell';
import { mountInspector, type InspectorController } from '../ui/inspector';
import { handleSelectionShortcut, handleUndoShortcut } from '../ui/keyboardShortcuts';
import {
  mountTimeline,
  type TimelineCallbacks,
  type TimelineController,
  type TimelineMode,
} from '../ui/timeline';
import { assetUrl } from '../viewer/assetUrl';
import { frameLesson } from '../viewer/lessonCamera';
import { CameraPresetTween } from '../viewer/cameraPresetTween';
import { createViewer, type Viewer } from '../viewer/createRenderer';
import { disposeObjectTree } from '../viewer/disposeObjectTree';
import { ModuleLoader, type LoadedModule } from '../viewer/moduleLoader';
import { StudyViews } from '../viewer/studyViews';
import { PartDisplayController } from '../viewer/partDisplayController';
import { GuidedPartTransforms, stagingShift, type Placement } from '../viewer/guidedPartTransforms';
import { SelectionController } from '../viewer/selectionController';
import { AxisDragController } from '../viewer/axisDragController';
import { CutawayController } from '../viewer/cutawayController';
import { LightingController } from '../viewer/lightingController';
import type { VisibilityController } from '../viewer/visibilityController';
import {
  AdaptiveQualityController,
  QUALITY_PROFILES,
  type QualityMode,
} from '../viewer/qualityController';

export interface App {
  readonly manifest: AssemblyManifest;
  readonly shell: AppShell;
  readonly viewer: Viewer;
  readonly moduleLoader: ModuleLoader;
  readonly assemblyState: AssemblyState;
  readonly selectionController: SelectionController | null;
  readonly axisDragController: AxisDragController | null;
  readonly visibilityController: VisibilityController | null;
  readonly cutawayController: CutawayController | null;
  readonly lightingController: LightingController | null;
  readonly assemblyTree: AssemblyTreeController | null;
  readonly inspector: InspectorController | null;
  readonly timeline: TimelineController | null;
  readonly guidedSequence: GuidedSequence;
  readonly qualityController: AdaptiveQualityController;
  readonly guidedPlaybackActive: boolean;
  readonly freeDragEnabled: boolean;
  readonly preloadReady: Promise<void>;
  cancelGuidedPlayback(): void;
  undoLastMove(): void;
  resetAssembly(): void;
  dispose(): void;
}

export interface AppDependencies {
  loadManifest?: () => Promise<AssemblyManifest>;
  mountShell?: (container: HTMLElement, manifest: AssemblyManifest) => AppShell;
  createViewer?: (container: HTMLElement) => Viewer;
  createModuleLoader?: (manifest: AssemblyManifest) => ModuleLoader;
  mountTimeline?: (
    host: HTMLElement,
    manifest: AssemblyManifest,
    callbacks: TimelineCallbacks,
  ) => TimelineController;
  requestAnimationFrame?: (callback: FrameRequestCallback) => number;
  cancelAnimationFrame?: (handle: number) => void;
  prefersReducedMotion?: () => boolean;
}

export function resetVisibilityAndRestoreSelection(
  visibility: Pick<VisibilityController, 'resetVisibility'>,
  selection: Pick<SelectionController, 'selectedPartId' | 'select'> | null,
): string | null {
  visibility.resetVisibility();
  const selectedPartId = selection?.selectedPartId ?? null;
  selection?.select(selectedPartId);
  return selectedPartId;
}

async function loadPublicManifest(): Promise<AssemblyManifest> {
  const baseUrl = new URL(import.meta.env.BASE_URL, document.baseURI);
  const manifestUrl = new URL('assembly-manifest.json', baseUrl);
  const response = await fetch(assetUrl(manifestUrl.href));
  if (!response.ok) {
    throw new Error(`Unable to load assembly manifest (${response.status})`);
  }
  return parseManifest(await response.json());
}

export async function createApp(
  container: HTMLElement,
  dependencies: AppDependencies = {},
): Promise<App> {
  const appStartedAt = performance.now();
  const manifest = await (dependencies.loadManifest ?? loadPublicManifest)();
  const shell = (dependencies.mountShell ?? mountAppShell)(container, manifest);

  let viewer: Viewer;
  try {
    viewer = (dependencies.createViewer ?? createViewer)(shell.viewerHost);
  } catch (error) {
    shell.dispose();
    throw error;
  }

  const moduleLoader = (
    dependencies.createModuleLoader ?? ((value) => new ModuleLoader(value))
  )(manifest);
  let assemblyState = createAssemblyState(manifest);
  const guidedSequence = new GuidedSequence(manifest, assemblyState);
  const guidedTransforms = new GuidedPartTransforms(manifest);
  let disposed = false;

  const mountedModuleIds = new Set<string>();
  let loadingInitialAssembly = true;
  const viewportLabel = shell.root.querySelector?.('.hud-label');
  const coordinate = shell.root.querySelector?.('.hud-coordinate');
  const orbitHint = coordinate?.textContent ?? '';
  const mountedQualities = new Map<string, QualityLevel>();
  const moduleMountOperations = new Map<string, {
    readonly quality: QualityLevel;
    readonly promise: Promise<void>;
  }>();
  const displayController = viewer.partIndex
    ? new PartDisplayController(viewer.partIndex)
    : null;
  const visibilityController = displayController?.visibility ?? null;
  const studies = displayController && viewer.partIndex
    ? new StudyViews(displayController, viewer.partIndex, manifest)
    : null;
  const cutawayController = visibilityController && viewer.renderer && viewer.scene
    ? new CutawayController(viewer.renderer, viewer.scene, visibilityController)
    : null;
  const lightingController = visibilityController && viewer.renderer && viewer.scene
    ? new LightingController(viewer.renderer, viewer.scene, visibilityController)
    : null;

  let assemblyTree: AssemblyTreeController | null = null;
  let inspector: InspectorController | null = null;
  let timeline: TimelineController | null = null;
  let selectionController: SelectionController | null = null;
  let axisDragController: AxisDragController | null = null;
  let rangeGesture: {
    readonly partId: string;
    readonly startState: AssemblyState;
    readonly restoreRequired: boolean;
    progress: number;
  } | null = null;
  let selectionRequest = 0;
  const requestFrame = dependencies.requestAnimationFrame
    ?? ((callback: FrameRequestCallback) => window.requestAnimationFrame(callback));
  const cancelFrame = dependencies.cancelAnimationFrame
    ?? ((handle: number) => window.cancelAnimationFrame(handle));
  const reducedMotion = dependencies.prefersReducedMotion?.()
    ?? (typeof matchMedia !== 'undefined' && matchMedia('(prefers-reduced-motion: reduce)').matches);
  const cameraTween = viewer.camera && viewer.controls
    ? new CameraPresetTween(viewer.camera, viewer.controls, {
        reducedMotion,
        ...(viewer.partIndex ? { getVisibleObjects: () => viewer.partIndex.values() } : {}),
      })
    : null;
  let animationFrameId: number | null = null;
  let animationGeneration = 0;
  let previousFrameTime: number | null = null;
  let spreadFrame: number | null = null;
  let spreadGoal = 0;
  let publishedProgress = 0;
  let placement: Placement = 'guided';
  const pose = { lcd: 0, flash: 0, ports: 0, battery: 0, pitch: 0 };
  let targetPitch = 0;
  const open = { lcd: false, flash: false, ports: false, battery: false };
  let hingeFrame: number | null = null;
  let shutter: ReturnType<typeof mountShutterStudy> | null = null;
  let interactionMode: TimelineMode = 'guided';
  let highlightedStep: readonly string[] = [];
  const showStep = (ids: readonly string[]): void => {
    highlightedStep = ids;
    inspector?.showStep?.(ids);
    selectionController?.highlightStep(ids);
  };
  let switchMountedModules = async (_quality: QualityLevel): Promise<void> => undefined;
  const qualityController = new AdaptiveQualityController((quality) => {
    void switchMountedModules(quality);
  });
  let removeFrameObserver: (() => void) | null = null;

  const updateViewportLabel = (progress = averageProgress(assemblyState)): void => {
    if (shell.spreadButton) {
      const close = spreadFrame !== null ? spreadGoal === 1 : progress >= 1;
      const caption = close ? '收拢整机' : '一键爆炸';
      if (shell.spreadButton.textContent !== caption) {
        shell.spreadButton.textContent = caption;
        shell.spreadButton.title = close
          ? '将所有部件收回原位，保留所选观察范围'
          : '同时展开所有部件，保留所选观察范围';
      }
    }
    if (!viewportLabel) return;
    const count = mountedModuleIds.size;
    const total = manifest.modules.length;
    const stage = progress <= 0
      ? 'ASSEMBLED'
      : progress >= 1 ? 'EXPLODED' : `EXPLODE ${Math.round(progress * 100)}%`;
    const text = loadingInitialAssembly || count < total
      ? `${loadingInitialAssembly ? 'LOADING' : 'PARTIAL'} ${count} / ${total}`
      : `${stage} / ${qualityController.effectiveQuality.toUpperCase()}`;
    const label = studies?.active ? `${studies.active.name} · ${text}` : text;
    if (viewportLabel.textContent !== label) viewportLabel.textContent = label;
  };

  const setModuleStatus = (
    moduleId: string,
    status: 'idle' | 'loading' | 'ready' | 'failed',
    error?: string,
    quality: QualityLevel = qualityController.effectiveQuality,
  ): void => {
    shell.setModuleStatus(moduleId, status, error);
    const state = moduleLoader.getState(moduleId, quality);
    assemblyTree?.setModuleStatus(
      moduleId,
      status,
      error,
      state.retryCount,
      quality,
    );
  };

  const publishSceneMetrics = (): void => {
    const metrics = viewer.getPerformanceMetrics?.();
    if (!metrics) return;
    shell.root.dataset.totalTriangles = String(metrics.triangles);
    shell.root.dataset.textureBytes = metrics.textureBytes === null
      ? 'unavailable'
      : String(metrics.textureBytes);
    if (metrics.textureBytesUnavailableReason) {
      shell.root.dataset.textureBytesUnavailableReason =
        metrics.textureBytesUnavailableReason;
    } else {
      delete shell.root.dataset.textureBytesUnavailableReason;
    }
  };

  const publishAllPartTransformBasis = (): void => {
    if (!viewer.partIndex) {
      delete shell.root.dataset.allPartTransformBasis;
      return;
    }
    const transforms: Record<string, number[]> = {};
    for (const { partId } of manifest.parts) {
      const object = viewer.partIndex.get(partId);
      if (!object) continue;
      if (object.matrixAutoUpdate) object.updateMatrix();
      transforms[partId] = object.matrix.elements;
    }
    shell.root.dataset.allPartTransformBasis = JSON.stringify(transforms);
  };

  const attachLoadedModule = (loaded: LoadedModule): void => {
    if (mountedQualities.get(loaded.moduleId) === loaded.quality) return;
    const displaySnapshot = displayController?.snapshot();
    const selectedPartId = selectionController?.selectedPartId ?? null;
    try {
      viewer.addModule(loaded);
      mountedModuleIds.add(loaded.moduleId);
      mountedQualities.set(loaded.moduleId, loaded.quality);
      assemblyTree?.setLoadProgress(mountedModuleIds.size, manifest.modules.length);
      updateViewportLabel();
      if (displaySnapshot) displayController?.restore(displaySnapshot);
      else displayController?.apply();
      studies?.sync();
      cutawayController?.refresh();
      lightingController?.refresh();
      if (viewer.partIndex) guidedTransforms.apply(assemblyState, viewer.partIndex, placement, pose, shutter?.frame);
      publishAllPartTransformBasis();
      selectionController?.select(selectedPartId);
      updateSelectionUi(selectedPartId);
      axisDragController?.refreshHandle();
      publishSceneMetrics();
    } catch (error) {
      disposeObjectTree(loaded.root);
      throw error;
    }
  };

  const loadAndMountModule = (
    moduleId: string,
    quality: QualityLevel = qualityController.effectiveQuality,
  ): Promise<void> => {
    const existing = moduleMountOperations.get(moduleId);
    if (existing?.quality === quality) return existing.promise;
    if (!existing && mountedQualities.get(moduleId) === quality) {
      setModuleStatus(moduleId, 'ready', undefined, quality);
      return Promise.resolve();
    }
    const before = existing?.promise.catch(() => undefined) ?? Promise.resolve();
    let operation: Promise<void>;
    operation = before.then(async () => {
      if (disposed) return;
      setModuleStatus(moduleId, 'loading', undefined, quality);
      try {
        const state = moduleLoader.getState(moduleId, quality);
        const loaded = await (state.status === 'failed'
          ? moduleLoader.retry(moduleId, quality)
          : moduleLoader.load(moduleId, quality));
        if (disposed) {
          disposeObjectTree(loaded.root);
          return;
        }
        attachLoadedModule(loaded);
        setModuleStatus(moduleId, 'ready', undefined, quality);
      } catch (error) {
        if (disposed) return;
        setModuleStatus(
          moduleId,
          'failed',
          error instanceof Error ? error.message : String(error),
          quality,
        );
        throw error;
      }
    }).finally(() => {
      if (moduleMountOperations.get(moduleId)?.promise === operation) {
        moduleMountOperations.delete(moduleId);
      }
    });
    moduleMountOperations.set(moduleId, { quality, promise: operation });
    return operation;
  };

  const publishQuality = (): void => {
    const effective = qualityController.effectiveQuality;
    shell.root.dataset.qualityMode = qualityController.mode;
    shell.root.dataset.qualityEffective = effective;
    updateViewportLabel();
    viewer.setQualityProfile?.(QUALITY_PROFILES[effective]);
    lightingController?.setQualityEnvironmentIntensity(
      QUALITY_PROFILES[effective].environmentIntensity,
    );
    assemblyTree?.setQuality(qualityController.mode, effective);
  };

  switchMountedModules = async (quality: QualityLevel): Promise<void> => {
    if (disposed) return;
    publishQuality();
    await Promise.allSettled(
      [...new Set([...mountedModuleIds, ...moduleMountOperations.keys()])]
        .map((moduleId) => loadAndMountModule(moduleId, quality)),
    );
    if (disposed || quality !== qualityController.effectiveQuality) return;
    publishQuality();
  };

  const setQualityMode = async (mode: QualityMode): Promise<void> => {
    const previousQuality = qualityController.effectiveQuality;
    qualityController.setMode(mode);
    publishQuality();
    if (qualityController.effectiveQuality === previousQuality) {
      await switchMountedModules(qualityController.effectiveQuality);
    }
  };

  const publishSelectedTransformBasis = (partId: string | null): void => {
    const object = partId ? viewer.partIndex?.get(partId) : undefined;
    if (coordinate && object) {
      // WebGL is Y-up. Show the selected part's actual pivot in the
      // source scene's Z-up coordinate system, converted back to mm.
      object.updateWorldMatrix(true, false);
      const m = object.matrixWorld.elements;
      const mm = (value: number) => (Math.round(value * 10_000) / 10).toFixed(1);
      coordinate.textContent = `X ${mm(m[12])}  Y ${mm(-m[14])}  Z ${mm(m[13])} mm`;
    }
    if (!object) {
      if (coordinate) coordinate.textContent = orbitHint;
      delete shell.root.dataset.selectedTransformBasis;
      return;
    }
    if (object.matrixAutoUpdate) object.updateMatrix();
    shell.root.dataset.selectedTransformBasis = object.matrix.elements
      .slice(0, 16)
      .map((value) => Number(value.toPrecision(15)))
      .join(',');
  };

  const updateSelectionUi = (partId: string | null): void => {
    viewer.invalidate?.();
    assemblyTree?.select(partId);
    inspector?.select(partId);
    if (!partId) selectionController?.highlightStep(highlightedStep);
    inspector?.setActionState(partId && displayController
      ? displayController.getState(partId)
      : { hidden: false, isolated: false, transparent: false });
    axisDragController?.refreshHandle();
    publishSelectedTransformBasis(partId);
  };

  const focusPart = (partId: string): void => {
    const part = manifest.parts.find((entry) => entry.partId === partId);
    if (!selectionController?.focus(partId, part?.explodeAxis)) return;
    cameraTween?.cancel();
    shell.root.dataset.cameraTweenActive = 'false';
  };

  const selectTreePart = async (partId: string): Promise<void> => {
    const request = ++selectionRequest;
    const part = manifest.parts.find((candidate) => candidate.partId === partId);
    if (!part) return;
    await loadAndMountModule(part.moduleId);
    if (disposed || request !== selectionRequest) return;
    if (studies?.active && !studies.contains(partId)) changeStudy('all', false);
    selectionController?.select(partId);
    focusPart(partId);
    if (typeof matchMedia !== 'undefined' && matchMedia('(max-width: 980px)').matches) {
      shell.viewerHost.scrollIntoView?.({ block: 'nearest', behavior: reducedMotion ? 'instant' : 'smooth' });
    }
  };

  const loadAllModules = async (): Promise<void> => {
    if (loadingInitialAssembly || mountedModuleIds.size === manifest.modules.length) return;
    await Promise.allSettled(
      manifest.modules.filter((module) => !mountedModuleIds.has(module.moduleId))
        .map((module) => loadAndMountModule(module.moduleId)),
    );
    if (!disposed && !selectionController?.selectedPartId && !cameraTween?.active) {
      viewer.fitAssembly?.();
    }
  };

  const formatProgress = (value: number): string => {
    if (value === 0 || value === 1) return String(value);
    return String(Number(value.toFixed(6)));
  };

  const averageProgress = (state: AssemblyState): number => {
    const values = manifest.parts.map((part) => state.progress[part.partId] ?? 0);
    return values.length === 0
      ? 0
      : values.reduce((sum, value) => sum + value, 0) / values.length;
  };

  const closeHinges = (): void => {
    if (hingeFrame !== null) cancelFrame(hingeFrame);
    hingeFrame = null;
    pose.pitch = targetPitch = 0;
    for (const id of HINGE_IDS) {
      if (open[id]) inspector?.setHingeState?.(id, false);
      open[id] = false;
      pose[id] = 0;
    }
    shell.root.dataset.hingeMoving = 'false';
  };

  const showLcdAngle = (): void => {
    const visible = !studies?.active || ['monitor', 'module-07'].includes(studies.active.id);
    inspector?.setLcdAngle?.(pose.pitch, visible && open.lcd && pose.lcd === 1);
  };

  const aimAtHinge = (preset: string): void => {
    cameraTween?.start(preset);
    shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
    if (cameraTween?.active) ensureAnimationFrame();
  };

  const toggleHinge = (id: HingeId): void => {
    if (disposed || guidedSequence.snapshot().isPlaying || averageProgress(assemblyState) !== 0) return;
    let showBody = false;
    if (studies?.active) {
      const joint = manifest.articulations?.find((entry) => entry.id === id);
      if (!joint?.partIds.every((key) => studies.contains(key))) {
        changeStudy('all', false);
        showBody = true;
      }
    }
    open[id] = !open[id];
    inspector?.setHingeState?.(id, open[id]);
    if (id === 'lcd') {
      targetPitch = 0;
      if (open.lcd) aimAtHinge('assembled');
      else if (studies?.active && ['monitor', 'module-07'].includes(studies.active.id)) aimAtHinge('rear');
    } else if (showBody || (open[id] && (id === 'ports' || id === 'battery'))) {
      aimAtHinge(id === 'flash' ? 'assembled' : id);
    }
    animatePose();
  };

  const setLcdPitch = (degrees: number, immediate: boolean): void => {
    if (disposed || !open.lcd || pose.lcd !== 1 || !Number.isFinite(degrees)) return;
    targetPitch = Math.max(-90, Math.min(180, degrees));
    if (immediate) pose.pitch = targetPitch;
    else aimAtHinge(degrees === 180 ? 'rear' : degrees === 0 ? 'assembled' : degrees > 0 ? 'lcd-up' : 'lcd-down');
    animatePose(immediate);
  };

  const animatePose = (immediate = false): void => {
    if (hingeFrame !== null) cancelFrame(hingeFrame);
    const from = { ...pose };
    const delta = Math.abs(targetPitch - from.pitch);
    const pitchMs = delta ? Math.min(420, 120 + delta * 1.7) : 0;
    let start: number | null = null;
    const draw = (timestamp: number): void => {
      if (disposed) return;
      start ??= timestamp;
      let moving = false;
      const elapsed = timestamp - start;
      const ease = (a: number, b: number, duration: number, delay = 0): number => {
        if (a === b || reducedMotion || elapsed >= duration + delay) return b;
        moving = true;
        const t = Math.max(0, (elapsed - delay) / duration);
        return a + (b - a) * t * t * (3 - 2 * t);
      };
      // Zero the outboard swivel before returning the panel to its recess.
      // Restarting mid-flight takes both joints from the current pose.
      pose.pitch = ease(from.pitch, targetPitch, pitchMs);
      for (const key of HINGE_IDS) {
        const target = open[key] ? 1 : 0;
        const duration = (key === 'lcd' ? 480 : 240) * Math.abs(target - from[key]);
        pose[key] = ease(from[key], target, duration, key === 'lcd' ? pitchMs : 0);
      }
      showLcdAngle();
      if (viewer.partIndex) guidedTransforms.apply(assemblyState, viewer.partIndex, placement, pose, shutter?.frame);
      axisDragController?.refreshHandle();
      viewer.invalidate?.(moving);
      if (!cameraTween?.active) viewer.fitAssembly?.();
      shell.root.dataset.hingeMoving = String(moving);
      if (!moving) {
        publishAllPartTransformBasis();
        publishSelectedTransformBasis(selectionController?.selectedPartId ?? null);
      }
      hingeFrame = moving ? requestFrame(draw) : null;
    };
    shell.root.dataset.hingeMoving = String(!reducedMotion);
    if (reducedMotion || immediate) draw(performance.now());
    else hingeFrame = requestFrame(draw);
  };

  const publishSequence = (
    progressAttribute?: number,
    globalProgress?: number,
    applyCameraPreset = false,
  ): void => {
    if (progressAttribute !== undefined) {
      publishedProgress = progressAttribute;
      placement = globalProgress === undefined ? 'guided' : 'spread';
      closeHinges();
      shutter?.stop();
    }
    const snapshot = guidedSequence.snapshot();
    assemblyState = snapshot.assembly;
    const fraction = globalProgress ?? averageProgress(assemblyState);
    const stepping = placement === 'guided' && (snapshot.isPlaying
      || (snapshot.normalizedTime > 0 && snapshot.normalizedTime < 1));
    showStep(stepping && snapshot.currentStep ? snapshot.currentStep.partIds : []);
    shutter?.setActive(studies?.active?.id === 'gate', fraction > 0 || snapshot.isPlaying);
    updateViewportLabel(fraction);
    shell.root.dataset.assemblyProgress = formatProgress(publishedProgress);
    shell.root.setAttribute('data-assembly-progress', formatProgress(publishedProgress));
    shell.root.dataset.interactionMode = interactionMode;
    shell.root.dataset.guidedPlaybackActive = String(
      interactionMode === 'guided' && snapshot.isPlaying,
    );
    shell.root.dataset.freeDragEnabled = String(interactionMode === 'free');
    guidedTransforms.apply(assemblyState, viewer.partIndex ?? new Map(), placement, pose, shutter?.frame);
    viewer.invalidate?.(snapshot.isPlaying || globalProgress !== undefined);
    // A timeline jump changes the bounds before the next render. Fit the
    // preset to the newly positioned parts, including direct jumps to 100%.
    if (applyCameraPreset && snapshot.currentStep) {
      const atRest = snapshot.normalizedTime === 0 && !snapshot.isPlaying;
      // The layout is staged for this oblique line of sight. Keep the same
      // frame of reference through the sequence instead of flipping each
      // time a small group leaves from a different side.
      cameraTween?.start(studies?.active?.direction ?? (atRest ? 'assembled' : 'three-quarter'));
    } else if (progressAttribute !== undefined && cameraTween?.followingPreset && !cameraTween.active) {
      // Parts continue moving after the shorter camera transition ends.
      // Orbiting or focusing a part cancels tracking until the next preset.
      viewer.fitAssembly?.();
    }
    shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
    publishAllPartTransformBasis();
    inspector?.updateAssemblyState(assemblyState);
    timeline?.render(snapshot, fraction);
    axisDragController?.refreshHandle();
    publishSelectedTransformBasis(selectionController?.selectedPartId ?? null);
  };

  const publishFreeAssembly = (nextState: AssemblyState, global = false): void => {
    if (disposed) return;
    if (global) placement = { layout: 'spread', baseline: { ...nextState.progress } };
    else if (placement === 'spread' || placement === 'guided') {
      placement = { layout: placement, baseline: { ...assemblyState.progress } };
    }
    const selectedId = selectionController?.selectedPartId;
    if (selectedId && !global && typeof placement !== 'string' && viewer.camera && viewer.controls) {
      const part = manifest.parts.find(p => p.partId === selectedId);
      const offset = part && stagingShift(part, placement,
        assemblyState.progress[selectedId] ?? 0, nextState.progress[selectedId] ?? 0);
      if (offset && offset.lengthSq() > 1e-12) {
        const { camera, controls } = viewer;
        const halfHeight = camera.position.distanceTo(controls.target) * Math.tan(camera.fov * Math.PI / 360);
        // An overview must stay fixed, even when the part travels far.
        if (offset.length() > halfHeight * Math.min(1, camera.aspect) * .6) {
          camera.position.add(offset);
          controls.target.add(offset);
          camera.updateMatrixWorld();
          axisDragController?.rebase(selectedId, offset);
        }
      }
    }
    if (averageProgress(nextState) > 0 || global) closeHinges();
    assemblyState = nextState;
    showStep([]);
    guidedSequence.replaceAssemblyState(nextState);
    publishedProgress = averageProgress(nextState);
    shutter?.setActive(studies?.active?.id === 'gate', publishedProgress > 0);
    updateViewportLabel(publishedProgress);
    const snapshot = guidedSequence.snapshot();
    shell.root.dataset.assemblyProgress = formatProgress(publishedProgress);
    shell.root.setAttribute('data-assembly-progress', formatProgress(publishedProgress));
    shell.root.dataset.interactionMode = interactionMode;
    shell.root.dataset.guidedPlaybackActive = 'false';
    shell.root.dataset.freeDragEnabled = String(interactionMode === 'free');
    shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
    guidedTransforms.apply(assemblyState, viewer.partIndex ?? new Map(), placement, pose, shutter?.frame);
    viewer.invalidate?.(global || axisDragController?.isDragging || Boolean(rangeGesture));
    publishAllPartTransformBasis();
    inspector?.updateAssemblyState(assemblyState);
    timeline?.render(snapshot, publishedProgress);
    axisDragController?.refreshHandle();
    publishSelectedTransformBasis(selectionController?.selectedPartId ?? null);
  };

  const cloneAssemblyState = (state: AssemblyState): AssemblyState => ({
    manifest: state.manifest,
    progress: { ...state.progress },
    history: state.history.map((move) => ({ ...move })),
  });

  const abortAllFreeGestures = (): AssemblyState => {
    const rangeStart = rangeGesture?.startState ?? null;
    const axisStart = axisDragController?.abort() ?? null;
    rangeGesture = null;
    inspector?.abortProgressGesture();
    return cloneAssemblyState(rangeStart ?? axisStart ?? assemblyState);
  };

  const undoFreeMove = (): void => {
    if (interactionMode !== 'free' || disposed) return;
    const baseline = abortAllFreeGestures();
    publishFreeAssembly(undoLastMoveState(baseline));
  };

  const resetFreeAssembly = (): void => {
    if (disposed) return;
    stopGuidedMotion();
    const baseline = abortAllFreeGestures();
    closeHinges();
    shutter?.stop();
    const nextState = resetAssemblyState(baseline);
    if (interactionMode === 'free') {
      placement = 'physical';
      publishFreeAssembly(nextState);
    }
    else {
      assemblyState = nextState;
      guidedSequence.replaceAssemblyState(nextState);
      guidedSequence.seek(0);
      publishSequence(0, 0);
    }
    // The part inspector retains its selection after a reset. Keep the
    // handle reachable for the next drag, including fasteners on the rear.
    const selected = selectionController?.selectedPartId;
    if (interactionMode === 'free' && selected) focusPart(selected);
    else viewer.fitAssembly?.('assembled');
  };

  const runAnimationFrame = (timestamp: number, generation: number): void => {
    if (generation !== animationGeneration || disposed) return;
    animationFrameId = null;
    const delta = previousFrameTime === null ? 0 : Math.max(0, timestamp - previousFrameTime);
    previousFrameTime = timestamp;
    const before = guidedSequence.snapshot();
    if (before.isPlaying) guidedSequence.tick(delta);
    const snapshot = before.isPlaying ? guidedSequence.snapshot() : before;
    const finished = before.isPlaying && !snapshot.isPlaying;
    // A camera-only transition need not rebuild the inspector, timeline or
    // serialized matrices of every part on every animation frame.
    if (before.isPlaying) publishSequence(snapshot.normalizedTime, undefined, finished);
    if (!finished) cameraTween?.tick(delta);
    shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
    if (snapshot.isPlaying || cameraTween?.active) {
      animationFrameId = requestFrame((nextTimestamp) => {
        runAnimationFrame(nextTimestamp, generation);
      });
    } else {
      previousFrameTime = null;
    }
  };

  const ensureAnimationFrame = (): void => {
    if (disposed || animationFrameId !== null) return;
    previousFrameTime = null;
    const generation = animationGeneration;
    animationFrameId = requestFrame((timestamp) => {
      runAnimationFrame(timestamp, generation);
    });
  };

  const stopGuidedMotion = (): AssemblyState => {
    guidedSequence.pause();
    cameraTween?.cancel();
    animationGeneration += 1;
    if (animationFrameId !== null) cancelFrame(animationFrameId);
    animationFrameId = null;
    previousFrameTime = null;
    return cloneAssemblyState(guidedSequence.snapshot().assembly);
  };

  const cancelGuidedPlayback = (): void => {
    stopGuidedMotion();
    publishSequence();
  };

  const changeStudy = (id: string, frame = true): void => {
    if (!studies || disposed) return;
    if (guidedSequence.snapshot().isPlaying) cancelGuidedPlayback();
    shutter?.stop();
    selectionController?.select(null);
    studies.set(id);
    viewer.invalidate?.();
    if (shell.studyView) {
      shell.studyView.value = studies.active?.id ?? 'all';
      shell.studyView.dataset.active = String(Boolean(studies.active));
    }
    shell.root.dataset.study = studies.active?.id ?? 'all';
    showLcdAngle();
    shutter?.setActive(studies.active?.id === 'gate', averageProgress(assemblyState) > 0);
    if (frame) {
      cameraTween?.start(studies.active?.direction ?? (averageProgress(assemblyState) ? 'three-quarter' : 'assembled'));
      shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
      if (cameraTween?.active) ensureAnimationFrame();
    }
    updateViewportLabel();
  };
  if (manifest.shutterStudy && shell.viewerHost.parentElement && viewer.partIndex) {
    shutter = mountShutterStudy(shell.viewerHost.parentElement, manifest.shutterStudy, (frame, moving) => {
      guidedTransforms.apply(assemblyState, viewer.partIndex, placement, pose, frame);
      viewer.invalidate?.(moving);
      publishAllPartTransformBasis();
      publishSelectedTransformBasis(selectionController?.selectedPartId ?? null);
      axisDragController?.refreshHandle();
    });
  }
  const onStudyChange = (): void => changeStudy(shell.studyView?.value ?? 'all');
  shell.studyView?.addEventListener('change', onStudyChange);

  const seekGuided = (normalizedTime: number): void => {
    const previous = guidedSequence.snapshot();
    guidedSequence.seek(normalizedTime);
    if (normalizedTime > 0) void loadAllModules();
    const snapshot = guidedSequence.snapshot();
    publishSequence(
      snapshot.normalizedTime,
      undefined,
      snapshot.activeStepIndex !== previous.activeStepIndex
        || (!cameraTween?.followingPreset && previous.normalizedTime === 0 && normalizedTime > 0)
        || (normalizedTime !== previous.normalizedTime && (normalizedTime === 0 || normalizedTime === 1)),
    );
    if (cameraTween?.active) ensureAnimationFrame();
  };

  if (
    shell.assemblyPanel &&
    shell.inspectorPanel &&
    viewer.renderer?.domElement &&
    viewer.camera &&
    viewer.assemblyRoot &&
    viewer.outlinePass &&
    viewer.partIndex
  ) {
    assemblyTree = mountAssemblyTree(shell.assemblyPanel, manifest, {
      onSelectPart: selectTreePart,
      onLoadAll: loadAllModules,
      onRetryModule: async (moduleId) => {
        const missing = !mountedModuleIds.has(moduleId);
        await loadAndMountModule(moduleId);
        if (missing && !loadingInitialAssembly && !disposed
          && !selectionController?.selectedPartId && !cameraTween?.active) viewer.fitAssembly?.();
      },
      onQualityChange: setQualityMode,
    });
    selectionController = new SelectionController({
      canvas: viewer.renderer.domElement,
      camera: viewer.camera,
      controls: viewer.controls,
      assemblyRoot: viewer.assemblyRoot,
      outlinePass: viewer.outlinePass,
      partIndex: viewer.partIndex,
    });
    inspector = mountInspector(shell.inspectorPanel, manifest, assemblyState, {
      onFocus: focusPart,
      onHide: (partId) => {
        displayController?.toggleHidden(partId);
        selectionController?.select(partId);
        updateSelectionUi(partId);
      },
      onIsolate: (partId) => {
        displayController?.toggleIsolation(partId);
        selectionController?.select(partId);
        updateSelectionUi(partId);
      },
      onTransparency: (partId) => {
        displayController?.toggleTransparency(partId);
        updateSelectionUi(partId);
      },
      onVisibilityReset: () => {
        if (studies?.active) changeStudy('all');
        const selectedPartId = visibilityController
          ? resetVisibilityAndRestoreSelection(visibilityController, selectionController)
          : (selectionController?.selectedPartId ?? null);
        updateSelectionUi(selectedPartId);
      },
      onCutawayToggle: (enabled) => {
        cutawayController?.setEnabled(enabled);
        viewer.setCutawayPlane?.(enabled && cutawayController ? cutawayController.plane : null);
      },
      onCutawayAxis: (axis) => { cutawayController?.setAxis(axis); viewer.invalidate?.(); },
      onCutawayOffset: (offset) => { cutawayController?.setOffset(offset); viewer.invalidate?.(true); },
      onLightingPreset: (preset) => { lightingController?.setPreset(preset); viewer.invalidate?.(); },
      onHingeToggle: toggleHinge,
      onLcdPitch: setLcdPitch,
      onCameraPreset: (preset) => {
        if (preset === 'assembled' && studies?.active) changeStudy('all', false);
        cameraTween?.start(preset);
        shell.root.dataset.cameraTweenActive = String(cameraTween?.active ?? false);
        if (cameraTween?.active) ensureAnimationFrame();
      },
      onResetSelection: () => { selectionController?.select(null); },
      onProgressGesture: (partId, progress, phase) => {
        if (interactionMode !== 'free') return;
        if (phase === 'begin') {
          const axisStart = axisDragController?.abort() ?? null;
          const startState = cloneAssemblyState(axisStart ?? assemblyState);
          rangeGesture = {
            partId,
            startState,
            restoreRequired: axisStart !== null,
            progress: startState.progress[partId] ?? 0,
          };
          return;
        }
        const gesture = rangeGesture;
        if (!gesture || gesture.partId !== partId) return;
        if (phase === 'preview') {
          const moved = setPartProgress(gesture.startState, partId, progress);
          const preview = moved === gesture.startState
            ? gesture.startState
            : { ...moved, history: gesture.startState.history.map((move) => ({ ...move })) };
          gesture.progress = preview.progress[partId] ?? gesture.startState.progress[partId] ?? 0;
          publishFreeAssembly(preview);
          return;
        }
        rangeGesture = null;
        if (phase === 'cancel') {
          publishFreeAssembly(gesture.startState);
          return;
        }
        const from = gesture.startState.progress[partId] ?? 0;
        if (gesture.progress === from) {
          if (gesture.restoreRequired) publishFreeAssembly(gesture.startState);
          return;
        }
        publishFreeAssembly(setPartProgress(gesture.startState, partId, gesture.progress));
      },
      onPartLesson: (partId, practice) => {
        const index = manifest.steps.findIndex(step => step.partIds.includes(partId));
        if (index < 0) return;
        stopGuidedMotion();
        abortAllFreeGestures();
        if (studies?.active) changeStudy('all', false);
        visibilityController?.resetVisibility();
        selectionController?.select(partId);
        inspector?.setActionState({ hidden: false, isolated: false, transparent: false });
        interactionMode = practice ? 'free' : 'guided';
        inspector?.setFreeMode(practice);
        timeline?.setMode(interactionMode);
        // One step lasts 30 frames. Frame 12 ends the axial motion before
        // the group travels to its spaced-out position in the drawing.
        const time = (index + (practice ? 0 : 12 / 30)) / manifest.steps.length;
        guidedSequence.seek(time);
        void loadAllModules();
        if (practice) {
          const start = cloneAssemblyState(guidedSequence.snapshot().assembly);
          placement = { layout: 'guided', baseline: { ...start.progress } };
          closeHinges();
          shutter?.stop();
          publishFreeAssembly(start);
        } else {
          publishSequence(time);
        }
        const part = manifest.parts.find(p => p.partId === partId);
        const root = viewer.partIndex.get(partId);
        if (root && part && viewer.controls && frameLesson(viewer.camera, viewer.controls.target, root, part, !practice)) {
          viewer.controls.update();
          axisDragController?.refreshHandle();
          viewer.invalidate?.();
        } else focusPart(partId);
        if (typeof matchMedia !== 'undefined' && matchMedia('(max-width: 980px)').matches) {
          shell.viewerHost.scrollIntoView?.({ block: 'nearest', behavior: reducedMotion ? 'instant' : 'smooth' });
        }
      },
      onInspectStepPart: (partId) => {
        cancelGuidedPlayback();
        void selectTreePart(partId);
      },
      onSelectDependency: (partId) => { void selectTreePart(partId); },
      onUndoMove: undoFreeMove,
      onResetAssembly: resetFreeAssembly,
    });
    inspector.setFreeMode(false);
    selectionController.onSelectionChange((partId) => {
      selectionRequest += 1;
      displayController?.reconcileSelection(partId);
      selectionController?.select(partId);
      updateSelectionUi(partId);
    });
    assemblyTree.setLoadProgress(0, manifest.modules.length);
    assemblyTree.setQuality(qualityController.mode, qualityController.effectiveQuality);
  }

  if (
    viewer.renderer?.domElement
    && viewer.camera
    && viewer.scene
    && viewer.partIndex
  ) {
    axisDragController = new AxisDragController({
      canvas: viewer.renderer.domElement,
      camera: viewer.camera,
      controls: viewer.controls,
      scene: viewer.scene,
      manifest,
      partIndex: viewer.partIndex,
      getAssemblyState: () => assemblyState,
      setAssemblyState: publishFreeAssembly,
      getSelectedPartId: () => selectionController
        ? selectionController.selectedPartId
        : (viewer.partIndex.keys().next().value ?? null),
      isEnabled: () => interactionMode === 'free' && !shutter?.frame,
      isPartHidden: (partId) => displayController?.getState(partId).hidden ?? false,
    });
  }

  const applySpread = (progress: number): void => {
    const baseline = abortAllFreeGestures();
    stopGuidedMotion();
    cameraTween?.orientExplosion(averageProgress(baseline), progress);
    assemblyState = {
      ...setGlobalExplode(baseline, progress),
      history: [],
    };
    // Align the cursor while retaining the simultaneous spread as the
    // visible state. Next, Previous and Reverse now start at the slider.
    if (interactionMode === 'guided') guidedSequence.seek(progress);
    guidedSequence.replaceAssemblyState(assemblyState);
    if (interactionMode === 'free') publishFreeAssembly(assemblyState, true);
    else publishSequence(progress, progress);
    viewer.fitAssembly?.();
  };
  const stopSpread = (): void => {
    if (spreadFrame === null) return;
    cancelFrame(spreadFrame);
    spreadFrame = null;
    updateViewportLabel();
  };
  const toggleSpread = (): void => {
    if (disposed) return;
    const from = averageProgress(assemblyState);
    const target = spreadFrame !== null ? 1 - spreadGoal : from >= 1 ? 0 : 1;
    stopSpread();
    stopGuidedMotion();
    spreadGoal = target;
    const uniform = manifest.parts.every(p => Math.abs((assemblyState.progress[p.partId] ?? 0) - from) < 1e-7);
    // Don't pull already removed parts back towards the body at the start
    // of a simultaneous spread when the student was working part by part.
    if (reducedMotion || !uniform || from === target) {
      applySpread(target);
      return;
    }
    const start = performance.now();
    const duration = Math.max(160, Math.abs(target - from) * 620);
    const tick = (now: number): void => {
      if (disposed || spreadFrame === null) return;
      const t = Math.max(0, Math.min(1, (now - start) / duration));
      if (t === 1) spreadFrame = null;
      applySpread(t === 1 ? target : from + (target - from) * t * t * (3 - 2 * t));
      if (t < 1) spreadFrame = requestFrame(tick);
    };
    spreadFrame = requestFrame(tick);
    updateViewportLabel();
  };
  const interruptSpread = (event: Event): void => {
    if (spreadFrame !== null && event.target !== shell.spreadButton) stopSpread();
  };
  const interruptEvents = ['pointerdown', 'click', 'input', 'change', 'wheel'] as const;
  shell.spreadButton?.addEventListener('click', toggleSpread);
  for (const event of interruptEvents) shell.root.addEventListener?.(event, interruptSpread, true);

  if (shell.timelinePanel) {
    timeline = (dependencies.mountTimeline ?? mountTimeline)(shell.timelinePanel, manifest, {
      onModeChange(mode) {
        if (mode === 'free') {
          const currentAssembly = stopGuidedMotion();
          interactionMode = mode;
          inspector?.setFreeMode(true);
          timeline?.setMode(mode);
          publishFreeAssembly({ ...currentAssembly, history: [] });
          return;
        }
        const baseline = abortAllFreeGestures();
        interactionMode = mode;
        inspector?.setFreeMode(false);
        timeline?.setMode(mode);
        assemblyState = baseline;
        publishedProgress = averageProgress(baseline);
        guidedSequence.replaceAssemblyState(baseline);
        seekGuided(publishedProgress);
      },
      onReverse() {
        if (interactionMode !== 'guided' || publishedProgress <= 0) return;
        if (guidedSequence.snapshot().reversing) {
          cancelGuidedPlayback();
          return;
        }
        guidedSequence.seek(publishedProgress);
        guidedSequence.playReverse();
        void loadAllModules();
        publishSequence(publishedProgress, undefined, true);
        ensureAnimationFrame();
      },
      onTogglePlay() {
        if (interactionMode !== 'guided') return;
        const snapshot = guidedSequence.snapshot();
        if (snapshot.isPlaying && !snapshot.reversing) {
          cancelGuidedPlayback();
          return;
        }
        const playhead = publishedProgress >= 1 ? 0 : publishedProgress;
        guidedSequence.seek(playhead);
        guidedSequence.play();
        void loadAllModules();
        publishSequence(playhead, undefined, true);
        ensureAnimationFrame();
      },
      onPrevious() {
        if (interactionMode !== 'guided') return;
        const previousStepIndex = guidedSequence.snapshot().activeStepIndex;
        guidedSequence.previous();
        const snapshot = guidedSequence.snapshot();
        publishSequence(snapshot.normalizedTime, undefined, snapshot.activeStepIndex !== previousStepIndex || snapshot.normalizedTime === 0 || snapshot.normalizedTime === 1);
        if (cameraTween?.active) ensureAnimationFrame();
      },
      onNext() {
        if (interactionMode !== 'guided') return;
        const previousStepIndex = guidedSequence.snapshot().activeStepIndex;
        guidedSequence.next();
        void loadAllModules();
        const snapshot = guidedSequence.snapshot();
        publishSequence(snapshot.normalizedTime, undefined, snapshot.activeStepIndex !== previousStepIndex || snapshot.normalizedTime === 0 || snapshot.normalizedTime === 1);
        if (cameraTween?.active) ensureAnimationFrame();
      },
      onSeek(normalizedTime) {
        if (interactionMode === 'guided') seekGuided(normalizedTime);
      },
      onGlobalExplode(progress) {
        stopSpread();
        applySpread(progress);
      },
    });
    timeline.setMode(interactionMode);
    publishSequence(0);
  }

  const clearLabels = shell.labelToggle
    ? mountPartCallouts(shell.viewerHost, shell.labelToggle, viewer, manifest, {
        selected: () => selectionController?.selectedPartId ?? null,
        step: () => highlightedStep,
        clip: () => cutawayController?.enabled ? cutawayController.plane : null,
        pick: (id) => {
          if (guidedSequence.snapshot().isPlaying) cancelGuidedPlayback();
          selectionController?.select(id);
        },
      })
    : null;
  if (shell.labelToggle) shell.labelToggle.disabled = !clearLabels;

  publishQuality();
  removeFrameObserver = viewer.onFrame?.((frameTimeMs, cameraMoving, now) => {
    qualityController.observeFrame(frameTimeMs, cameraMoving, now);
  }) ?? null;

  const handleKeyDown = (event: KeyboardEvent): void => {
    if (event.key === 'Escape' && axisDragController?.isDragging) {
      event.preventDefault();
      axisDragController.cancel();
      return;
    }
    if (interactionMode === 'free' && handleUndoShortcut(event, undoFreeMove)) return;
    handleSelectionShortcut(
      event,
      () => selectionController?.select(null),
      () => assemblyTree?.focusSearch(),
    );
  };
  if (selectionController) document.addEventListener('keydown', handleKeyDown);

  // The manifest marks the chassis and shell as priority requests. Start
  // these first, then fetch the rest without waiting for a user gesture.
  // Reveal once, with the available parts framed even if a module failed.
  viewer.assemblyRoot.visible = false;
  shell.viewerHost.setAttribute?.('aria-busy', 'true');
  const loadGroup = (priority: boolean) => Promise.allSettled(
    manifest.modules.filter((module) => module.preload === priority)
      .map((module) => loadAndMountModule(module.moduleId)),
  );
  const priorityReady = loadGroup(true).then(() => {
    if (disposed) return;
    shell.root.dataset.initialLoadMs = String(
      Number((performance.now() - appStartedAt).toFixed(3)),
    );
  });
  const preloadReady = Promise.all([priorityReady, loadGroup(false)]).then(() => {
    if (disposed) return;
    loadingInitialAssembly = false;
    if (shell.studyView) shell.studyView.disabled = false;
    if (shell.spreadButton) shell.spreadButton.disabled = false;
    viewer.assemblyRoot.visible = true;
    viewer.invalidate?.();
    shell.viewerHost.setAttribute?.('aria-busy', 'false');
    shell.root.dataset.allModulesLoadMs = String(
      Number((performance.now() - appStartedAt).toFixed(3)),
    );
    if (selectionController?.selectedPartId) selectionController.select(selectionController.selectedPartId);
    else if (!cameraTween?.active) viewer.fitAssembly?.();
    updateViewportLabel();
    publishSceneMetrics();
  });

  return {
    manifest,
    shell,
    viewer,
    moduleLoader,
    get assemblyState() { return assemblyState; },
    selectionController,
    axisDragController,
    visibilityController,
    cutawayController,
    lightingController,
    assemblyTree,
    inspector,
    timeline,
    guidedSequence,
    qualityController,
    get guidedPlaybackActive() {
      return interactionMode === 'guided' && guidedSequence.snapshot().isPlaying;
    },
    get freeDragEnabled() { return interactionMode === 'free'; },
    preloadReady,
    cancelGuidedPlayback,
    undoLastMove: undoFreeMove,
    resetAssembly: resetFreeAssembly,
    dispose() {
      if (disposed) return;
      disposed = true;
      closeHinges();
      selectionRequest += 1;
      if (selectionController) document.removeEventListener('keydown', handleKeyDown);
      if (animationFrameId !== null) cancelFrame(animationFrameId);
      animationFrameId = null;
      animationGeneration += 1;
      previousFrameTime = null;
      guidedSequence.pause();
      removeFrameObserver?.();
      removeFrameObserver = null;
      stopSpread();
      shell.spreadButton?.removeEventListener('click', toggleSpread);
      for (const event of interruptEvents) shell.root.removeEventListener?.(event, interruptSpread, true);
      shell.studyView?.removeEventListener('change', onStudyChange);
      clearLabels?.();
      shutter?.dispose();
      cameraTween?.dispose();
      timeline?.dispose();
      axisDragController?.dispose();
      selectionController?.dispose();
      assemblyTree?.dispose();
      inspector?.dispose();
      cutawayController?.dispose();
      lightingController?.dispose();
      displayController?.dispose();
      moduleLoader.dispose();
      viewer.dispose();
      shell.dispose();
    },
  };
}
