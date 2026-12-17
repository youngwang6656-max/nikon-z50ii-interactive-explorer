import { Box3, Mesh, Object3D, PerspectiveCamera, Spherical, Vector3 } from 'three';

export interface CameraControlsLike {
  readonly target: Vector3;
  addEventListener(type: 'start', listener: () => void): void;
  removeEventListener(type: 'start', listener: () => void): void;
}
export interface CameraPresetTweenOptions {
  durationMs?: number;
  reducedMotion?: boolean;
  getVisibleObjects?: () => Iterable<Object3D>;
  fitPadding?: number;
}

export const ASSEMBLED_VIEW = [0.094, 0.074, 0.205] as const;

const PRESET_OFFSETS = {
  assembled: ASSEMBLED_VIEW,
  front: [0, 0.04, 0.25],
  rear: [0, 0.04, -0.25],
  left: [-0.25, 0.04, 0],
  right: [0.25, 0.04, 0],
  top: [0, 0.25, -0.02],
  bottom: [0, -0.25, 0.02],
  ports: [0.25, 0.027, 0.052],
  'lcd-up': [0.115, 0.218, 0.142],
  'lcd-down': [0.115, -0.218, 0.142],
  battery: [-0.05, -0.25, 0.085],
  'three-quarter': [0.18, 0.10, 0.25],
} as const;

const OPENING_DIRECTION = new Vector3(...ASSEMBLED_VIEW).normalize();
const EXPLODED_DIRECTION = new Vector3(...PRESET_OFFSETS['three-quarter']).normalize();
const DEFAULT_DURATION_MS = 480;
const DEFAULT_FIT_PADDING = 1.12;

export function fitVisibleAssembly(
  camera: PerspectiveCamera,
  objects: Iterable<Object3D>,
  direction: Vector3,
  padding = DEFAULT_FIT_PADDING,
): { target: Vector3; distance: number } | null {
  const back = direction.clone().normalize();
  const right = new Vector3().crossVectors(camera.up, back);
  if (right.lengthSq() < 1e-10) right.set(1, 0, 0);
  right.normalize();
  const up = new Vector3().crossVectors(back, right);
  const tanY = Math.tan(camera.getEffectiveFOV() * Math.PI / 360) / padding;
  const tanX = tanY * camera.aspect;
  // Each side of the frustum imposes a minimum camera distance. Project
  // individual parts so empty corners of an exploded assembly cost no space.
  const planes = [
    right.clone().divideScalar(tanX).add(back),
    right.clone().divideScalar(-tanX).add(back),
    up.clone().divideScalar(tanY).add(back),
    up.clone().divideScalar(-tanY).add(back),
    back,
  ];
  const limits = planes.map(() => -Infinity);
  const bounds = new Box3().makeEmpty();
  const point = new Vector3();
  const include = () => {
    bounds.expandByPoint(point);
    for (let j = 0; j < planes.length; j++) {
      limits[j] = Math.max(limits[j]!, point.dot(planes[j]!));
    }
  };
  for (const root of objects) {
    root.updateWorldMatrix(true, true);
    root.traverseVisible((object) => {
      if (!(object instanceof Mesh) || !object.geometry) return;
      if (object.userData.includeShutterTravel) {
        // The frame origin is at the top crossbar. Include both parking
        // positions when fitting the camera, without chasing the moving blades.
        for (const y of [-.0312, .0062]) {
          for (const x of [-.0134, .0134]) {
            point.set(x, y, .0023).applyMatrix4(object.matrixWorld);
            include();
          }
        }
      }
      if (!object.geometry.boundingBox) object.geometry.computeBoundingBox();
      const box = object.geometry.boundingBox;
      if (!box || box.isEmpty()) return;
      for (let i = 0; i < 8; i++) {
        point.set(
          i & 1 ? box.max.x : box.min.x,
          i & 2 ? box.max.y : box.min.y,
          i & 4 ? box.max.z : box.min.z,
        ).applyMatrix4(object.matrixWorld);
        include();
      }
    });
  }
  if (bounds.isEmpty()) return null;
  const target = bounds.getCenter(new Vector3());
  // For widely separated parts the centre of the 3D bounds can be far
  // from the centre in perspective. Balance opposite frustum limits.
  // Blend over the transition out of a body-sized volume to avoid a jump.
  const span = bounds.getSize(point).length();
  const u = Math.max(0, Math.min(1, (span - .25) / .12));
  const t = u * u * (3 - 2 * u);
  if (t > 0) {
    target.addScaledVector(right, t * ((limits[0]! - limits[1]!) * tanX / 2 - target.dot(right)));
    target.addScaledVector(up, t * ((limits[2]! - limits[3]!) * tanY / 2 - target.dot(up)));
  }
  const distance = Math.max(0.01, ...planes.map((plane, i) =>
    limits[i]! - target.dot(plane) + (plane === back ? camera.near : 0),
  ));
  return { target, distance };
}

export function frameAssembly(
  camera: PerspectiveCamera,
  controls: Pick<CameraControlsLike, 'target'>,
  root: Object3D,
  previousAspect?: number,
): void {
  const direction = camera.position.clone().sub(controls.target);
  const fit = fitVisibleAssembly(camera, [root], direction);
  if (!fit) return;
  if (previousAspect && controls.target.distanceTo(fit.target) > 0.0001) {
    // Preserve a part focus or deliberate pan through a layout change. Focus
    // is constrained by the shorter viewport axis, like SelectionController.
    direction.multiplyScalar(Math.min(1, previousAspect) / Math.min(1, camera.aspect));
  } else {
    controls.target.copy(fit.target);
    direction.setLength(fit.distance);
  }
  camera.position.copy(controls.target).add(direction);
  camera.lookAt(controls.target);
}

function easeInOutCubic(value: number): number {
  return value < 0.5
    ? 4 * value * value * value
    : 1 - ((-2 * value + 2) ** 3) / 2;
}

export class CameraPresetTween {
  private readonly durationMs: number;
  private readonly reducedMotion: boolean;
  private readonly getVisibleObjects: (() => Iterable<Object3D>) | undefined;
  private readonly fitPadding: number;
  private readonly from = new Spherical();
  private readonly destination = new Spherical();
  private readonly orbit = new Spherical();
  private readonly direction = new Vector3();
  private initialScale = 1;
  private readonly fromTarget = new Vector3();
  private readonly toTarget = new Vector3();
  private readonly to = new Vector3();
  private elapsedMs = 0;
  private running = false;
  private following = false;
  private disposed = false;

  private readonly cancelForUserOrbit = (): void => {
    this.cancel();
  };

  constructor(
    private readonly camera: PerspectiveCamera,
    private readonly controls: CameraControlsLike,
    options: CameraPresetTweenOptions = {},
  ) {
    this.durationMs = Number.isFinite(options.durationMs) && (options.durationMs ?? 0) > 0
      ? options.durationMs!
      : DEFAULT_DURATION_MS;
    this.reducedMotion = options.reducedMotion ?? false;
    this.getVisibleObjects = options.getVisibleObjects;
    this.fitPadding = Number.isFinite(options.fitPadding) && (options.fitPadding ?? 0) > 0
      ? options.fitPadding!
      : DEFAULT_FIT_PADDING;
    controls.addEventListener('start', this.cancelForUserOrbit);
  }

  get active(): boolean {
    return this.running;
  }

  get followingPreset(): boolean {
    return this.following;
  }

  orientExplosion(from: number, to: number): void {
    if (this.disposed) return;
    const offset = this.camera.position.clone().sub(this.controls.target);
    const distance = offset.length();
    // The global slider can reveal more of the depth as the parts separate.
    // Leave any user-chosen viewing angle alone.
    this.direction.lerpVectors(OPENING_DIRECTION, EXPLODED_DIRECTION, from).normalize();
    if (offset.normalize().dot(this.direction) < 0.999999) return;
    this.direction.lerpVectors(OPENING_DIRECTION, EXPLODED_DIRECTION, to).setLength(distance);
    this.camera.position.copy(this.controls.target).add(this.direction);
    this.camera.lookAt(this.controls.target);
  }

  start(presetName: string): void {
    if (this.disposed) return;
    this.following = true;
    const presetOffset = PRESET_OFFSETS[presetName as keyof typeof PRESET_OFFSETS]
      ?? PRESET_OFFSETS['three-quarter'];
    const offset = new Vector3(...presetOffset);
    this.fromTarget.copy(this.controls.target);
    this.toTarget.copy(this.fromTarget);
    if (this.getVisibleObjects) {
      const fit = fitVisibleAssembly(this.camera, this.getVisibleObjects(), offset, this.fitPadding);
      if (fit) {
        this.toTarget.copy(fit.target);
        offset.setLength(fit.distance);
      }
    }
    this.to.copy(this.toTarget).add(offset);
    this.direction.copy(this.camera.position).sub(this.fromTarget);
    this.from.setFromVector3(this.direction);
    this.destination.setFromVector3(offset);
    // Orbit along the shorter arc, including when switching from front to rear.
    const angle = this.destination.theta - this.from.theta;
    this.destination.theta = this.from.theta + Math.atan2(Math.sin(angle), Math.cos(angle));
    this.elapsedMs = 0;

    if (this.reducedMotion) {
      this.controls.target.copy(this.toTarget);
      this.camera.position.copy(this.to);
      this.camera.lookAt(this.controls.target);
      this.running = false;
      return;
    }
    this.running = !this.camera.position.equals(this.to) || !this.fromTarget.equals(this.toTarget);
    const initialFit = this.running && this.getVisibleObjects && this.from.radius > 0
      ? fitVisibleAssembly(this.camera, this.getVisibleObjects(), this.direction, this.fitPadding)
      : null;
    this.initialScale = initialFit ? this.from.radius / initialFit.distance : 1;
  }

  tick(milliseconds: number): void {
    if (!this.running || !Number.isFinite(milliseconds) || milliseconds <= 0) return;
    this.elapsedMs = Math.min(this.durationMs, this.elapsedMs + milliseconds);
    const progress = this.elapsedMs / this.durationMs;
    const t = easeInOutCubic(progress);
    this.orbit.set(
      1,
      this.from.phi + (this.destination.phi - this.from.phi) * t,
      this.from.theta + (this.destination.theta - this.from.theta) * t,
    );
    this.direction.setFromSpherical(this.orbit);
    const fit = this.getVisibleObjects
      ? fitVisibleAssembly(this.camera, this.getVisibleObjects(), this.direction, this.fitPadding)
      : null;
    this.controls.target.lerpVectors(this.fromTarget, fit?.target ?? this.toTarget, t);
    // Between two narrow side views the full width can pass through frame.
    // Ease out of any user zoom while fitting the current angle and geometry.
    const distance = fit
      ? fit.distance * (this.initialScale + (1 - this.initialScale) * t)
      : this.from.radius + (this.destination.radius - this.from.radius) * t;
    if (!fit && progress >= 1) this.camera.position.copy(this.to);
    else this.camera.position.copy(this.controls.target).addScaledVector(this.direction, distance);
    this.camera.lookAt(this.controls.target);
    if (progress >= 1) this.running = false;
  }

  cancel(): void {
    this.running = false;
    this.following = false;
  }

  dispose(): void {
    if (this.disposed) return;
    this.cancel();
    this.controls.removeEventListener('start', this.cancelForUserOrbit);
    this.disposed = true;
  }
}
