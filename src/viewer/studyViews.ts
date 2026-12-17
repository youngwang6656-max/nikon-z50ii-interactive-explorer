import type { AssemblyManifest } from '../domain/manifest';
import type { Object3D } from 'three';
import type { PartDisplayController, PartDisplaySnapshot } from './partDisplayController';

function parts(group: number, ...indices: number[]): string[] {
  return indices.map((i) => `Z50II-0${group}-${String(i).padStart(3, '0')}`);
}

interface Study {
  id: string;
  name: string;
  direction: string;
  parts: string[];
}

// Visibility only. Never rewrite the position, parent or dependency of a part.
export const STUDIES: readonly Study[] = [
  { id: 'board', name: '主板与芯片', direction: 'front', parts: parts(4, 1, 2, 3, 4, 5, 10, 11, 12) },
  { id: 'optics', name: '卡口与光路', direction: 'three-quarter', parts: parts(3, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12) },
  { id: 'gate', name: '快门与传感器', direction: 'front', parts: parts(3, 6, 7, 8, 9, 10, 11, 12) },
  { id: 'media', name: '电池与存储', direction: 'three-quarter', parts: parts(5, 1, 2, 3, 4, 5, 6, 7, 8) },
  { id: 'finder', name: '取景与闪光', direction: 'three-quarter', parts: parts(6, 1, 2, 3, 4, 5, 6, 7, 8, 9) },
  { id: 'io', name: '侧面接口', direction: 'ports', parts: parts(8, 1, 2, 3, 4, 5) },
  { id: 'monitor', name: '翻转屏与铰链', direction: 'rear', parts: parts(7, 2, 3, 4, 5, 6, 7) },
];

const captions = ['骨架', '外壳与操作', '卡口与快门', '主板与散热', '供电与存储', '取景与闪光', '后屏与操作', '接口与排线'];

// Complete modules in the order and numbering of the Blender collections.
// Keep these distinct from studies, which deliberately omit occluding parts.
export function moduleStudies(manifest: AssemblyManifest): Study[] {
  return manifest.modules.map(m => {
    const prefix = m.moduleId.slice(0, 2);
    return {
      id: 'module-' + prefix,
      name: prefix + ' ' + (captions[Number(prefix) - 1] ?? m.nameZh),
      direction: 'three-quarter',
      parts: manifest.parts.filter(p => p.moduleId === m.moduleId).map(p => p.partId),
    };
  });
}

export class StudyViews {
  private readonly choices: readonly Study[];
  private saved: PartDisplaySnapshot | null = null;
  private filter: Set<string> | null = null;
  private current: Study | undefined;

  constructor(
    private readonly display: PartDisplayController,
    private readonly items: ReadonlyMap<string, Object3D>,
    manifest?: AssemblyManifest,
  ) {
    this.choices = manifest ? [...STUDIES, ...moduleStudies(manifest)] : STUDIES;
  }

  get active(): Study | undefined { return this.current; }

  contains(id: string): boolean { return this.filter?.has(id) ?? true; }

  set(id: string): void {
    if (id === (this.current?.id ?? 'all')) return;
    const next = this.choices.find((entry) => entry.id === id);
    if (!next && id !== 'all') return;
    const frame = this.items.get('Z50II-03-008');
    if (frame) delete frame.userData.includeShutterTravel;
    this.current = next;
    this.filter = next ? new Set(next.parts) : null;
    if (next) {
      this.saved ??= this.display.snapshot();
      this.display.visibility.resetVisibility();
      this.sync();
    } else if (this.saved) {
      this.display.restore(this.saved);
      this.saved = null;
    }
  }

  sync(): void {
    const frame = this.items.get('Z50II-03-008');
    if (frame) frame.userData.includeShutterTravel = this.current?.id === 'gate';
    if (!this.filter) return;
    for (const [id, target] of this.items) {
      if (!this.filter.has(id)) this.display.visibility.hide(target);
    }
  }
}
