import type { Plane } from 'three';
import type { AssemblyManifest } from '../domain/manifest';
import type { Viewer } from '../viewer/createRenderer';
import { labelLayout, SurfaceIndex } from '../viewer/partLabels';

// Prefer landmarks from different layers over the largest outer panels.
// A selected part and the parts of a paused step take precedence.
const landmarks = [
  '03-001', '04-001', '03-009', '07-004', '05-001', '06-007', '02-002', '03-010',
  '01-001', '02-014', '05-006', '06-003', '03-006', '08-001', '07-005',
  '04-002', '02-010', '03-004', '08-007', '02-018', '02-007', '07-011',
].map(key => 'Z50II-' + key);
const short: Record<string,string> = {
  '03-001': 'Z 卡口', '03-009': 'DX 传感器', '03-010': '感光盖玻璃', '03-011': '传感器板',
  '07-004': '翻转屏玻璃', '05-001': 'EN-EL25a', '05-006': 'SD 卡', '06-007': '闪光灯',
  '06-003': '取景器目镜', '03-004': '卡口触点', '07-005': '屏幕铰臂', '07-006': '外铰臂',
  '04-002': '处理器', '08-001': 'USB-C', '08-002': 'HDMI', '08-003': '麦克风接口',
  '08-004': '耳机接口', '02-018': '镜头释放键', '02-010': '快门按钮', '04-005': '电源管理',
  '02-003': '顶壳', '08-006': '无线天线', '02-002': '握柄蒙皮', '06-001': '取景器内壳',
};
const svg = 'http://www.w3.org/2000/svg';

export function mountPartCallouts(
  host: HTMLElement, toggle: HTMLButtonElement, viewer: Viewer, manifest: AssemblyManifest,
  options: {
    selected(): string | null;
    step(): readonly string[];
    clip(): Plane | null;
    pick(id: string): void;
  },
): () => void {
  const keys = manifest.parts.map(p => p.partId);
  const overlay = document.createElement('div');
  overlay.className = 'part-callouts';
  overlay.setAttribute('role','group');
  overlay.setAttribute('aria-label','可见部件标注');
  overlay.hidden = true;
  host.append(overlay);
  let timer: number | null = null;
  let active = false;
  let index: SurfaceIndex | null = null;
  const update = (): void => {
    timer = null;
    if (!active) return;
    const width = host.clientWidth;
    const height = host.clientHeight;
    if (!width || !height) return;
    index ??= new SurfaceIndex(viewer.renderer, viewer.camera, viewer.partIndex);
    const priority = [options.selected(), ...options.step(), ...landmarks]
      .map(key => key ? keys.indexOf(key) + 1 : 0);
    const visible = index.read(keys,width,height,options.clip());
    const area = visible.reduce((n,row) => n + row.area, 0);
    const layout = labelLayout(visible.filter(p =>
      // Do not promote, for example, a sliver of PCB behind a seam into
      // a principal landmark, even if its name is high in the priority list.
      p.id === priority[0] || options.step().includes(keys[p.id-1]!)
      || p.area >= area * (keys[p.id-1] === 'Z50II-03-004' ? .0006 : .0014),
    ),width,height,priority);
    const compact = width < 560;
    const lines = document.createElementNS(svg, 'svg');
    lines.setAttribute('aria-hidden','true');
    lines.setAttribute('width', String(width));
    lines.setAttribute('height', String(height));
    const focused = (document.activeElement as HTMLElement | null)?.dataset?.partId;
    const restoreFocus = overlay.contains(document.activeElement);
    overlay.replaceChildren(lines);
    overlay.hidden = false;
    for (const {id,x,y,side,center} of layout) {
      const part = manifest.parts[id - 1]!;
      const code = part.partId.slice(6);
      const selected = part.partId === options.selected();
      const text = short[code] ?? part.nameZh;
      const label = document.createElement('button');
      label.className = 'part-callout';
      label.type = 'button';
      label.textContent = text;
      label.title = `${part.partId} · ${part.nameZh} / ${part.nameEn}`;
      label.setAttribute('aria-pressed',String(selected));
      label.setAttribute('aria-label',`${text} · ${code}`);
      label.dataset.partId = part.partId;
      label.dataset.side = side;
      label.style.top = center + 'px';
      label.addEventListener('click', () => options.pick(part.partId));
      const direction = side === 'left' ? 1 : -1;
      const start = side === 'left' ? 10 : width - 10;
      const nearEdge = Math.abs(x - start) < (compact ? 80 : 110);
      const bend = nearEdge ? x : start + direction * (compact ? 76 : 108);
      const line = document.createElementNS(svg, 'path');
      line.setAttribute('d', `M${start} ${center} H${bend} L${x} ${y}`);
      const dot = document.createElementNS(svg, 'circle');
      dot.setAttribute('cx',String(x));
      dot.setAttribute('cy',String(y));
      dot.setAttribute('r',selected ? '4.5' : '3.2');
      if (selected) line.setAttribute('class','active');
      lines.append(line,dot);
      overlay.append(label);
    }
    if (restoreFocus) {
      const target = Array.from(overlay.querySelectorAll('button')).find(el => el.dataset.partId === focused);
      (target ?? toggle).focus({preventScroll:true});
    }
  };
  const schedule = (moving: boolean): void => {
    if (!active) return;
    if (timer !== null) window.clearTimeout(timer);
    if (moving) {
      overlay.hidden = true;
      timer = null;
    } else timer = window.setTimeout(update, 42);
  };
  const stop = viewer.onFrame((_dt,moving) => schedule(moving));
  const onToggle = (): void => {
    active = !active;
    toggle.setAttribute('aria-pressed',String(active));
    if (active) schedule(false);
    else {
      overlay.hidden = true;
      overlay.replaceChildren();
    }
  };
  toggle.addEventListener('click',onToggle);
  return () => {
    stop();
    if (timer !== null) window.clearTimeout(timer);
    toggle.removeEventListener('click',onToggle);
    overlay.remove();
    index?.dispose();
  };
}
