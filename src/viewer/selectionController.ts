import {
  Box3,
  Mesh,
  Object3D,
  PerspectiveCamera,
  Raycaster,
  Sphere,
  Vector2,
  Vector3,
} from 'three';

export interface OutlineSelectionTarget {
  selectedObjects: Object3D[];
}

export interface CameraControlsTarget {
  readonly target: Vector3;
  update(): boolean | void;
}

export interface SelectionHit {
  readonly object: Object3D;
  readonly distance: number;
  readonly point?: Vector3;
  readonly face?: { materialIndex: number } | null | undefined;
}

// Three's CPU ray tests include triangles removed by a material clip plane.
// Apply the same signed half-space as the fragment shader before picking.
export function isRenderedHit({ object, point, face }: SelectionHit): boolean {
  if (!(object instanceof Mesh)) return false;
  const material: import('three').Material = Array.isArray(object.material)
    ? object.material[face?.materialIndex ?? 0] : object.material;
  if (!material?.visible) return false;
  const planes = material.clippingPlanes;
  if (!point || !planes?.length) return true;
  return material.clipIntersection
    ? planes.some(p => p.distanceToPoint(point) >= 0)
    : planes.every(p => p.distanceToPoint(point) >= 0);
}

export interface SelectionControllerOptions {
  canvas: HTMLCanvasElement;
  camera: PerspectiveCamera;
  controls?: CameraControlsTarget;
  assemblyRoot: Object3D;
  outlinePass: OutlineSelectionTarget;
  partIndex: ReadonlyMap<string, Object3D>;
  intersect?: (
    raycaster: Raycaster,
    camera: PerspectiveCamera,
    assemblyRoot: Object3D,
  ) => readonly SelectionHit[];
}

type SelectionListener = (partId: string | null) => void;

interface ActivePointer {
  pointerId: number;
  originX: number;
  originY: number;
  maxMovement: number;
}

function isEffectivelyVisible(object: Object3D, boundary: Object3D): boolean {
  let current: Object3D | null = object;
  while (current) {
    if (!current.visible) return false;
    if (current === boundary) return true;
    current = current.parent;
  }
  return false;
}

function nearestPartId(object: Object3D, boundary: Object3D): string | null {
  let current: Object3D | null = object;
  while (current) {
    const partId = current.userData.partId;
    if (typeof partId === 'string' && partId.length > 0) return partId;
    if (current === boundary) return null;
    current = current.parent;
  }
  return null;
}

export class SelectionController {
  private readonly canvas: HTMLCanvasElement;
  private readonly camera: PerspectiveCamera;
  private readonly controls: CameraControlsTarget | undefined;
  private readonly assemblyRoot: Object3D;
  private readonly outlinePass: OutlineSelectionTarget;
  private readonly partIndex: ReadonlyMap<string, Object3D>;
  private readonly raycaster = new Raycaster();
  private readonly pointer = new Vector2();
  private readonly intersect: NonNullable<SelectionControllerOptions['intersect']>;
  private readonly listeners = new Set<SelectionListener>();
  private readonly pointerIds = new Set<number>();
  private readonly capturedPointerIds = new Set<number>();
  private activePointer: ActivePointer | null = null;
  private gestureInvalidated = false;
  private disposed = false;
  selectedPartId: string | null = null;

  constructor(options: SelectionControllerOptions) {
    this.canvas = options.canvas;
    this.camera = options.camera;
    this.controls = options.controls;
    this.assemblyRoot = options.assemblyRoot;
    this.outlinePass = options.outlinePass;
    this.partIndex = options.partIndex;
    this.intersect =
      options.intersect ??
      ((raycaster, _camera, assemblyRoot) =>
        raycaster.intersectObject(assemblyRoot, true));

    this.canvas.addEventListener('pointerdown', this.handlePointerDown);
    this.canvas.addEventListener('pointermove', this.handlePointerMove);
    this.canvas.addEventListener('pointerup', this.handlePointerUp);
    this.canvas.addEventListener('pointercancel', this.handlePointerCancel);
    this.canvas.addEventListener('lostpointercapture', this.handleLostPointerCapture);
  }

  onSelectionChange(listener: SelectionListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  highlightStep(ids: readonly string[]): void {
    if (this.disposed || this.selectedPartId) return;
    const outlined = this.outlinePass.selectedObjects;
    outlined.length = 0;
    for (const id of ids) {
      const part = this.partIndex.get(id);
      if (part && isEffectivelyVisible(part, this.assemblyRoot)) outlined.push(part);
    }
  }

  select(partId: string | null): void {
    if (this.disposed) return;
    const selected = partId ? this.partIndex.get(partId) : undefined;
    const nextPartId = selected ? partId : null;
    const outlined = selected && isEffectivelyVisible(selected, this.assemblyRoot)
      ? selected
      : null;
    this.outlinePass.selectedObjects.splice(
      0,
      this.outlinePass.selectedObjects.length,
      ...(outlined ? [outlined] : []),
    );
    if (this.selectedPartId === nextPartId) return;
    this.selectedPartId = nextPartId;
    this.listeners.forEach((listener) => listener(nextPartId));
  }

  pick(clientX: number, clientY: number): string | null {
    if (this.disposed) return null;
    const rect = this.canvas.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) {
      this.select(null);
      return null;
    }
    this.pointer.set(
      ((clientX - rect.left) / rect.width) * 2 - 1,
      -((clientY - rect.top) / rect.height) * 2 + 1,
    );
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const hit = this.intersect(this.raycaster, this.camera, this.assemblyRoot)
      .find((candidate) =>
        isRenderedHit(candidate) && isEffectivelyVisible(candidate.object, this.assemblyRoot),
      );
    const partId = hit ? nearestPartId(hit.object, this.assemblyRoot) : null;
    this.select(partId);
    return this.selectedPartId;
  }

  focus(partId: string, outward?: readonly [number, number, number]): boolean {
    if (this.disposed) return false;
    const object = this.partIndex.get(partId);
    if (!object) return false;
    object.updateWorldMatrix(true, true);
    const bounds = new Box3().setFromObject(object);
    if (bounds.isEmpty()) return false;
    const sphere = bounds.getBoundingSphere(new Sphere());
    const radius = Math.max(sphere.radius, 0.012);
    const halfFov = (this.camera.fov * Math.PI) / 360;
    const verticalDistance = radius / Math.max(Math.tan(halfFov), 0.01);
    const horizontalDistance = verticalDistance / Math.max(this.camera.aspect, 0.35);
    const distance = Math.max(verticalDistance, horizontalDistance) * 1.5;
    const direction = this.camera.position.clone().sub(sphere.center);
    if (direction.lengthSq() < 1e-8) direction.set(1, 0.65, 1);
    direction.normalize();
    if (outward) {
      // A rear screw viewed from the front is buried under the entire body.
      // Keep the outward vector oblique enough to project a draggable arrow.
      const axis = new Vector3(...outward).normalize();
      const facing = direction.dot(axis);
      if (axis.lengthSq() && (facing < .72 || facing > .96)) {
        const tangent = Math.abs(axis.y) > .8
          ? new Vector3(.24, 0, .4)
          : new Vector3(.32, .35, .29);
        tangent.addScaledVector(axis, -axis.dot(tangent)).setLength(.47);
        direction.copy(axis).add(tangent).normalize();
      }
    }
    this.camera.position.copy(sphere.center).addScaledVector(direction, distance);
    this.camera.near = Math.max(0.001, distance / 100);
    this.camera.far = Math.max(2, distance * 50);
    this.camera.updateProjectionMatrix();
    this.controls?.target.copy(sphere.center);
    this.controls?.update();
    this.camera.lookAt(sphere.center);
    return true;
  }

  dispose(): void {
    if (this.disposed) return;
    this.disposed = true;
    this.canvas.removeEventListener('pointerdown', this.handlePointerDown);
    this.canvas.removeEventListener('pointermove', this.handlePointerMove);
    this.canvas.removeEventListener('pointerup', this.handlePointerUp);
    this.canvas.removeEventListener('pointercancel', this.handlePointerCancel);
    this.canvas.removeEventListener('lostpointercapture', this.handleLostPointerCapture);
    for (const pointerId of [...this.capturedPointerIds]) this.releasePointer(pointerId);
    this.pointerIds.clear();
    this.activePointer = null;
    this.gestureInvalidated = false;
    this.outlinePass.selectedObjects.splice(0);
    this.listeners.clear();
  }

  private readonly handlePointerDown = (event: PointerEvent): void => {
    if (this.pointerIds.size > 0) {
      this.pointerIds.add(event.pointerId);
      this.capturePointer(event.pointerId);
      this.gestureInvalidated = true;
      return;
    }
    if (event.button !== 0 || event.isPrimary === false) return;
    this.pointerIds.add(event.pointerId);
    this.capturePointer(event.pointerId);
    this.activePointer = {
      pointerId: event.pointerId,
      originX: event.clientX,
      originY: event.clientY,
      maxMovement: 0,
    };
  };

  private readonly handlePointerMove = (event: PointerEvent): void => {
    const active = this.activePointer;
    if (!active || event.pointerId !== active.pointerId) return;
    active.maxMovement = Math.max(
      active.maxMovement,
      Math.hypot(event.clientX - active.originX, event.clientY - active.originY),
    );
  };

  private readonly handlePointerUp = (event: PointerEvent): void => {
    if (!this.pointerIds.has(event.pointerId)) return;
    const active = this.activePointer;
    if (active && event.pointerId === active.pointerId) {
      active.maxMovement = Math.max(
        active.maxMovement,
        Math.hypot(event.clientX - active.originX, event.clientY - active.originY),
      );
    }
    const shouldPick = active?.pointerId === event.pointerId &&
      !this.gestureInvalidated && active.maxMovement <= 5 && this.pointerIds.size === 1;
    this.finishPointer(event.pointerId);
    if (shouldPick) this.pick(event.clientX, event.clientY);
  };

  private readonly handlePointerCancel = (event: PointerEvent): void => {
    if (!this.pointerIds.has(event.pointerId)) return;
    this.gestureInvalidated = true;
    this.finishPointer(event.pointerId);
  };

  private readonly handleLostPointerCapture = (event: PointerEvent): void => {
    if (!this.capturedPointerIds.delete(event.pointerId)) return;
    this.gestureInvalidated = true;
    this.pointerIds.delete(event.pointerId);
    if (this.activePointer?.pointerId === event.pointerId) this.activePointer = null;
    if (this.pointerIds.size === 0) this.gestureInvalidated = false;
  };

  private capturePointer(pointerId: number): void {
    try {
      this.canvas.setPointerCapture(pointerId);
      this.capturedPointerIds.add(pointerId);
    } catch {
      // Some synthetic events and detached canvases cannot capture a pointer.
    }
  }

  private finishPointer(pointerId: number): void {
    this.pointerIds.delete(pointerId);
    if (this.activePointer?.pointerId === pointerId) this.activePointer = null;
    this.releasePointer(pointerId);
    if (this.pointerIds.size === 0) this.gestureInvalidated = false;
  }

  private releasePointer(pointerId: number): void {
    if (!this.capturedPointerIds.delete(pointerId)) return;
    try {
      this.canvas.releasePointerCapture(pointerId);
    } catch {
      // Capture may already be released by the browser during cancellation.
    }
  }
}
