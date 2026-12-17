import {
  Color, Mesh, MeshBasicMaterial, NoBlending, Object3D, type Plane, Scene,
  WebGLRenderTarget, type PerspectiveCamera, type WebGLRenderer,
} from 'three';

interface PixelAnchor { id: number; area: number; x: number; y: number }
export interface LabelPlacement extends PixelAnchor { side: 'left' | 'right'; center: number }

/** Locate an interior point, including on hollow or disconnected parts.
 * Edge distance keeps the leader off the contour. The centroid is only a
 * preference: an annular flange's center belongs to a different part. */
export function visibleCenters(rgba: Uint8Array, w: number, h: number): PixelAnchor[] {
  const table: Array<PixelAnchor | undefined> = [];
  const distance = new Uint16Array(w * h);
  const same = (k: number, id: number) => rgba[4 * k] === id ? distance[k]! : 0;
  for (let y = 0, i = 0; y < h; ++y) {
    for (let x = 0; x < w; ++x, ++i) {
      const id = rgba[i * 4]!;
      if (!id) continue;
      const row = table[id] ??= { id, area: 0, x: 0, y: 0 };
      row.x += x;
      row.y += y;
      row.area++;
      distance[i] = 1 + Math.min(x ? same(i - 1, id) : 0, same(i - w, id));
    }
  }

  const best = new Float32Array(256).fill(-Infinity);
  const result: PixelAnchor[] = [];
  for (let y = h - 1, i = w * h - 1; y >= 0; --y) {
    for (let x = w - 1; x >= 0; --x, --i) {
      const id = rgba[i * 4]!;
      if (!id) continue;
      const row = table[id]!;
      const radius = Math.min(distance[i]!, 1 + same(i + w, id), x < w - 1 ? 1 + same(i + 1, id) : 1);
      distance[i] = radius;
      const dx = x - row.x / row.area;
      const dy = y - row.y / row.area;
      const score = 3 * radius * radius - 0.037 * (dx * dx + dy * dy);
      if (score <= best[id]!) continue;
      best[id] = score;
      result[id] = { id, x: x + 0.5, y: h - y - 0.5, area: row.area };
    }
  }
  return result.filter(Boolean);
}

export function labelLayout(
  entries: PixelAnchor[], width: number, height: number, priority: number[],
): LabelPlacement[] {
  const compact = width < 560;
  const pitch = compact ? 48 : 40;
  const margin = compact ? 25 : 22;
  const cap = Math.min(compact ? 2 : (width > 1100 ? 6 : 5), Math.floor((height - margin * 2) / pitch) + 1);
  const score = (e: PixelAnchor) => {
    const rank = priority.indexOf(e.id);
    return rank < 0 ? e.area : 1e8 - rank;
  };
  const chosen: LabelPlacement[] = [];
  for (const p of [...entries].sort((a,b) => score(b) - score(a))) {
    const side = p.x < width / 2 ? 'left' : 'right';
    if (chosen.filter((c) => c.side === side).length >= cap) continue;
    if (chosen.some(c => Math.hypot(p.x - c.x, p.y - c.y) < (compact ? 27 : 36))) continue;
    chosen.push({ ...p, side, center: p.y });
  }
  for (const side of ['left','right']) {
    const group = chosen.filter(c => c.side === side).sort((a,b) => a.y - b.y);
    // Minimize total squared leader displacement in vertical order. A
    // heavily penalized slot covers a visible anchor in either edge column.
    // Prefix minima keep this linear in the height, even on large monitors.
    const slots = Math.max(1, Math.floor(height - margin * 2) + 1);
    const paths: Int32Array[] = [];
    let scores = new Float64Array(slots);
    const near = group.filter(c => Math.min(c.x, width - c.x) < (compact ? 88 : 120));
    for (const [k, row] of group.entries()) {
      const previous = scores;
      scores = new Float64Array(slots).fill(Infinity);
      const path = new Int32Array(slots);
      paths.push(path);
      let best = 0;
      for (let j = k * pitch; j < slots; ++j) {
        if (k && (j === k * pitch || previous[j - pitch]! < previous[best]!)) best = j - pitch;
        path[j] = best;
        const y = j + margin;
        const covered = near.some(point => Math.abs(point.y - y) < (compact ? 31 : 24));
        scores[j] = previous[best]! + (y - row.y) ** 2 + (covered ? height * height : 0);
      }
    }
    let i = scores.reduce((best,cost,j) => cost < scores[best]! ? j : best, 0);
    for (let k = group.length - 1; k >= 0; --k) {
      group[k]!.center = margin + i;
      i = paths[k]![i]!;
    }
  }
  return chosen;
}

/** A small depth-tested index pass, only after motion stops and labels are on.
 * Proxies borrow buffer geometry. They never reparent or modify the assets. */
export class SurfaceIndex {
  private readonly scene = new Scene();
  private readonly target = new WebGLRenderTarget(1, 1, { samples: 0 });
  private readonly proxies = new WeakMap<Mesh, Mesh>();
  private readonly materials = new Map<string, MeshBasicMaterial>();
  private bytes = new Uint8Array(0);

  constructor(
    private readonly renderer: WebGLRenderer, private readonly camera: PerspectiveCamera,
    private readonly index: ReadonlyMap<string, Object3D>,
  ) {}

  read(keys: readonly string[], width: number, height: number, clip: Plane | null): PixelAnchor[] {
    const scale = Math.min(1, 540 / width, 380 / height);
    const w = Math.max(1, Math.round(width * scale));
    const h = Math.max(1, Math.round(height * scale));
    const ids = new Map(keys.map((key, i) => [this.index.get(key), i + 1]));
    this.scene.clear();
    for (const [root, id] of ids) {
      if (!root) continue;
      let shown = true;
      root.traverseAncestors((ancestor) => { shown &&= ancestor.visible; });
      if (!shown) continue;
      const collect = (source: Object3D) => {
        if (!source.visible || (source !== root && ids.has(source))) return;
        if (source instanceof Mesh) {
          const original = Array.isArray(source.material) ? source.material[0] : source.material;
          if (original?.visible && original.opacity >= 0.2) {
            const key = id + '-' + original.side + '-' + Boolean(clip);
            let mat = this.materials.get(key);
            if (!mat) {
              mat = new MeshBasicMaterial({
                side: original.side, blending: NoBlending, toneMapped: false,
                clippingPlanes: clip ? [clip] : null,
              });
              mat.color.setRGB(id / 255, 0, 0);
              this.materials.set(key, mat);
            }
            let proxy = this.proxies.get(source);
            if (!proxy) {
              proxy = new Mesh(source.geometry, mat);
              proxy.matrixAutoUpdate = false;
              this.proxies.set(source, proxy);
            }
            proxy.material = mat;
            proxy.matrix.copy(source.matrixWorld);
            this.scene.add(proxy);
          }
        }
        source.children.forEach(collect);
      };
      collect(root);
    }
    const previous = this.renderer.getRenderTarget();
    const clear = this.renderer.getClearColor(new Color());
    const alpha = this.renderer.getClearAlpha();
    this.target.setSize(w,h);
    if (this.bytes.length !== 4*w*h) this.bytes = new Uint8Array(4*w*h);
    try {
      this.renderer.setRenderTarget(this.target);
      this.renderer.setClearColor(0, 1);
      this.renderer.clear();
      this.renderer.render(this.scene, this.camera);
      this.renderer.readRenderTargetPixels(this.target, 0, 0, w, h, this.bytes);
    } finally {
      this.renderer.setRenderTarget(previous);
      this.renderer.setClearColor(clear, alpha);
      this.scene.clear();
    }
    return visibleCenters(this.bytes, w, h)
      .filter((point) => point.area >= 4 && point.id <= keys.length)
      .map(p => ({...p, x: p.x * width / w, y: p.y * height / h}));
  }

  dispose(): void {
    this.target.dispose();
    this.materials.forEach(mat => mat.dispose());
    this.materials.clear();
    this.scene.clear();
  }
}
