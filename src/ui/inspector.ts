import type { AssemblyState } from '../domain/assemblyState';
import type { AssemblyManifest, HingeId } from '../domain/manifest';
import type { CutawayAxis } from '../viewer/cutawayController';
import type { LightingPreset } from '../viewer/lightingController';

export interface InspectorViewModel {
  partId: string;
  nameZh: string;
  nameEn: string;
  descriptionZh: string;
  descriptionEn: string;
  step: number;
  travel: string;
  reconstructionLabel: string;
  dependencies: string[];
  progressLabel: string;
  progressValue: number;
  missingDependencies: Array<{ partId: string; nameZh: string }>;
}

export interface InspectorCallbacks {
  onFocus(partId: string): void;
  onHide(partId: string): void;
  onIsolate(partId: string): void;
  onTransparency(partId: string): void;
  onVisibilityReset(): void;
  onCutawayToggle(enabled: boolean): void;
  onCutawayAxis(axis: CutawayAxis): void;
  onCutawayOffset(offset: number): void;
  onLightingPreset(preset: LightingPreset): void;
  onHingeToggle?(id: HingeId): void;
  onLcdPitch?(degrees: number, immediate: boolean): void;
  onCameraPreset(preset: string): void;
  onResetSelection(): void;
  onProgressGesture(
    partId: string,
    progress: number,
    phase: 'begin' | 'preview' | 'commit' | 'cancel',
  ): void;
  onPartLesson?(partId: string, practice: boolean): void;
  onInspectStepPart?(partId: string): void;
  onSelectDependency(partId: string): void;
  onUndoMove(): void;
  onResetAssembly(): void;
}

export interface InspectorController {
  select(partId: string | null): void;
  showStep?(ids: readonly string[]): void;
  updateAssemblyState(state: AssemblyState): void;
  setFreeMode(enabled: boolean): void;
  setHingeState?(id: HingeId, open: boolean): void;
  setLcdAngle?(degrees: number, ready: boolean): void;
  abortProgressGesture(): void;
  setActionState(state: { hidden: boolean; isolated: boolean; transparent: boolean }): void;
  dispose(): void;
}

export function createInspectorViewModel(
  manifest: AssemblyManifest,
  state: AssemblyState,
  partId: string,
): InspectorViewModel | null {
  const part = manifest.parts.find((candidate) => candidate.partId === partId);
  if (!part) return null;
  const parts = new Map(manifest.parts.map((candidate) => [candidate.partId, candidate]));
  // Directions are relative to the photographer looking at the rear LCD.
  const [x, y, z] = part.explodeAxis;
  const side = x > 0 ? '左' : x < 0 ? '右' : '';
  const depth = z > 0 ? '前' : z < 0 ? '后' : '';
  const height = y > 0 ? '上' : y < 0 ? '下' : '';
  return {
    travel: '向' + side + depth + height + ' · ' + Number((part.explodeDistance * 1000).toFixed(2)) + ' mm',
    partId,
    nameZh: part.nameZh,
    nameEn: part.nameEn,
    descriptionZh: part.descriptionZh,
    descriptionEn: part.descriptionEn,
    step: part.step,
    reconstructionLabel: part.isReferenceGeometry ? '参考级重建' : '实测几何',
    dependencies: part.dependsOn.map((dependencyId) => {
      const dependency = parts.get(dependencyId);
      return dependency ? `${dependency.nameZh} / ${dependency.nameEn}` : dependencyId;
    }),
    progressLabel: `${Math.round((state.progress[partId] ?? 0) * 100)}%`,
    progressValue: state.progress[partId] ?? 0,
    missingDependencies: part.dependsOn
      .filter((dependencyId) => (state.progress[dependencyId] ?? 0) < 1)
      .map((dependencyId) => ({
        partId: dependencyId,
        nameZh: parts.get(dependencyId)?.nameZh ?? dependencyId,
      })),
  };
}

function node<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const result = document.createElement(tag);
  result.className = className;
  if (text !== undefined) result.textContent = text;
  return result;
}

export function mountInspector(
  host: HTMLElement,
  manifest: AssemblyManifest,
  state: AssemblyState,
  callbacks: InspectorCallbacks,
): InspectorController {
  const root = node('div', 'inspector-root');
  const heading = node('div', 'panel-heading');
  const title = node('h2', 'panel-title', '部件信息');
  title.id = 'inspector-heading';
  heading.append(node('span', 'panel-index', '02'), title, node('span', 'panel-meta', 'INSPECTOR'));
  const content = node('div', 'inspector-content');
  const inspectionTools = node('section', 'inspection-tools');
  inspectionTools.setAttribute('aria-label', '活动部件、剖切、照明与相机视图');
  const toolsTitle = node('h3', 'inspection-tools-title', '检查工具 / Inspection');
  const visibilityReset = node('button', 'inspector-action inspection-wide', '重置可见性');
  visibilityReset.type = 'button';
  visibilityReset.dataset.action = 'visibility-reset';
  visibilityReset.dataset.testid = 'visibility-reset';
  const cutawayRow = node('div', 'inspection-tool-row');
  const cutawayToggle = node('button', 'inspector-action', '剖切');
  cutawayToggle.type = 'button';
  cutawayToggle.dataset.action = 'cutaway-toggle';
  cutawayToggle.dataset.testid = 'cutaway-toggle';
  cutawayToggle.setAttribute('aria-pressed', 'false');
  const cutawayAxis = node('select', 'inspection-select');
  cutawayAxis.dataset.testid = 'cutaway-axis';
  cutawayAxis.setAttribute('aria-label', '剖切轴');
  for (const axis of ['x', 'y', 'z'] as const) {
    const option = node('option', '', { x:'X · 左右', y:'Y · 上下', z:'Z · 前后' }[axis]);
    option.value = axis;
    cutawayAxis.append(option);
  }
  cutawayRow.append(cutawayToggle, cutawayAxis);
  const cutawayOffset = node('input', 'inspection-range');
  cutawayOffset.type = 'range';
  cutawayOffset.min = '-0.12';
  cutawayOffset.max = '0.12';
  cutawayOffset.step = '0.001';
  cutawayOffset.value = '0';
  cutawayOffset.dataset.testid = 'cutaway-offset';
  cutawayOffset.setAttribute('aria-label', '剖切面有符号偏移');
  const offsetText = (): void => {
    const millimeters = Math.round(Number(cutawayOffset.value) * 1000);
    cutawayOffset.setAttribute('aria-valuetext', millimeters + ' 毫米');
    cutawayToggle.textContent = cutawayEnabled ? '剖切 ' + millimeters + ' mm' : '剖切';
  };
  const lightingPreset = node('select', 'inspection-select inspection-wide');
  lightingPreset.dataset.testid = 'lighting-preset';
  lightingPreset.setAttribute('aria-label', '照明预设');
  for (const [value, label] of [
    ['studio', '浅灰摄影棚 / Studio'],
    ['dark', '深色摄影棚 / Dark'],
    ['inspection', '检查 / Inspection'],
  ] as const) {
    const option = node('option', '', label);
    option.value = value;
    lightingPreset.append(option);
  }
  const cameraViews = node('div', 'camera-preset-grid');
  for (const [value, label] of [
    ['front', '前'], ['rear', '后'], ['left', '左'],
    ['right', '右'], ['top', '顶'], ['bottom', '底'], ['three-quarter', '3/4'], ['assembled', '整机'],
  ] as const) {
    const button = node('button', 'camera-preset', label);
    button.type = 'button';
    button.dataset.action = 'camera-preset';
    button.dataset.preset = value;
    button.dataset.testid = `camera-preset-${value}`;
    button.setAttribute('aria-label', `${label}视图`);
    cameraViews.append(button);
  }
  const hinges = node('div', 'inspection-tool-row hinge-row');
  const hingeButtons = new Map<HingeId, HTMLButtonElement>();
  const names = {
    lcd: ['展开屏幕', '收回屏幕'], flash: ['弹起闪光灯', '收起闪光灯'],
    ports: ['打开接口盖', '合上接口盖'], battery: ['打开电池仓', '合上电池仓'],
  } as const;
  const hints = {
    lcd: '向外展开 180° 后，可调节屏幕俯仰角', flash: '绕灯头轴转动 72°',
    ports: '旋转至侧面，打开音频和数据接口盖 110°', battery: '旋转至底部，打开电池与存储卡仓盖 96°',
  } as const;
  hinges.setAttribute('role', 'group');
  hinges.setAttribute('aria-label', '机身活动部件');
  for (const { id } of manifest.articulations ?? []) {
    const button = node('button', 'inspector-action', names[id][0]);
    button.type = 'button';
    button.dataset.testid = button.dataset.action = `hinge-${id}`;
    button.setAttribute('aria-pressed', 'false');
    button.addEventListener('click', () => callbacks.onHingeToggle?.(id));
    hinges.append(button);
    hingeButtons.set(id, button);
  }
  const swivel = node('div', 'lcd-swivel');
  swivel.hidden = true;
  swivel.setAttribute('role', 'group');
  swivel.setAttribute('aria-label', '屏幕朝向');
  const angle = node('input', 'lcd-angle');
  angle.type = 'range';
  angle.dataset.testid = 'lcd-angle';
  angle.setAttribute('aria-label', '屏幕俯仰角');
  angle.step = '1';
  const tilt = manifest.articulations?.find((joint) => joint.id === 'lcd')?.swivel;
  const [minPitch, maxPitch] = tilt?.rangeDeg ?? [-90, 180];
  angle.min = String(minPitch);
  angle.max = String(maxPitch);
  angle.value = '0';
  angle.addEventListener('input', () => callbacks.onLcdPitch?.(Number(angle.value), true));
  const degrees = node('span', 'lcd-degrees', '0°');
  degrees.setAttribute('aria-hidden', 'true');
  const angles = node('div', 'lcd-slider');
  angles.append(angle, degrees);
  swivel.append(angles);
  const stops = new Map<number, HTMLButtonElement>();
  for (const [key, label, value] of [
    ['front', '自拍', 0], ['up', '朝上', 90], ['down', '朝下', -90], ['rear', '朝后', 180],
  ] as const) {
    const button = node('button', 'inspector-action', label);
    button.type = 'button';
    button.dataset.testid = `lcd-${key}`;
    button.title = `${label} · ${value}°`;
    button.addEventListener('click', () => callbacks.onLcdPitch?.(value, false));
    swivel.append(button);
    stops.set(value, button);
  }
  if (tilt) hinges.append(swivel);
  const updateHinges = (assembly: AssemblyState): void => {
    const moved = Object.values(assembly.progress).some((n) => n > 0);
    hingeButtons.forEach((button, id) => {
      if (button.disabled !== moved) button.disabled = moved;
      const hint = moved ? '复装机身后可操作' : hints[id];
      if (button.title !== hint) button.title = hint;
    });
  };
  updateHinges(state);
  inspectionTools.append(
    toolsTitle,
    ...(hingeButtons.size ? [hinges] : []),
    visibilityReset,
    cutawayRow,
    cutawayOffset,
    lightingPreset,
    cameraViews,
  );
  const footer = node('footer', 'inspector-footer');
  footer.append(
    node('span', 'notice-mark', '!'),
    node('p', 'notice-copy', '参考级内部结构，非 Nikon 原厂 CAD'),
  );
  root.append(heading, content, inspectionTools, footer);
  host.replaceChildren(root);
  // Keep a single set of accessible controls, in reach of the model on a
  // touch display. The same buttons retain their pressed state on rotation.
  const compact = typeof matchMedia !== 'undefined' ? matchMedia('(max-width: 980px)') : null;
  const stage = host.closest?.('.app-shell')?.querySelector('.viewer-region');
  const placeHinges = (): void => {
    if (!hingeButtons.size || !stage) return;
    if (compact?.matches) stage.append(hinges);
    else visibilityReset.before(hinges);
  };
  compact?.addEventListener('change', placeHinges);
  placeHinges();
  let currentPartId: string | null = null;
  let currentAssemblyState = state;
  let freeMode = false;
  let cutawayEnabled = false;
  offsetText();
  let activeProgressGesture: {
    readonly partId: string;
    readonly startProgress: number;
    pointerId: number | null;
    progress: number;
  } | null = null;

  const updateProgressElements = (): void => {
    if (!currentPartId) return;
    const value = currentAssemblyState.progress[currentPartId] ?? 0;
    const label = `${Math.round(value * 100)}%`;
    const input = content.querySelector<HTMLInputElement>('[data-progress-input="true"]');
    if (input) {
      input.value = String(Math.round(value * 1000));
      input.setAttribute('aria-valuetext', label);
      input.disabled = !freeMode;
    }
    const live = content.querySelector<HTMLOutputElement>('[data-testid="part-progress-live"]');
    if (live) {
      live.value = label;
      live.textContent = label;
    }
  };

  const updateDependencyWarning = (): void => {
    if (!currentPartId) return;
    const model = createInspectorViewModel(manifest, currentAssemblyState, currentPartId);
    const list = content.querySelector<HTMLUListElement>('[data-testid="dependency-warning"]');
    if (!model || !list) return;
    const signature = currentPartId + '/' + model.missingDependencies.map((p) => p.partId).join(',');
    if (list.dataset.signature === signature) return;
    list.dataset.signature = signature;
    if (model.missingDependencies.length === 0) {
      list.replaceChildren(node(
        'li',
        'dependency-ready',
        model.dependencies.length > 0 ? '前置条件已满足' : '无前置依赖 / None',
      ));
      list.dataset.locked = 'false';
      return;
    }
    const rows = model.missingDependencies.map((missing) => {
      const item = node('li', 'dependency-missing');
      const link = node('button', 'dependency-link', missing.nameZh);
      link.type = 'button';
      link.dataset.action = 'select-dependency';
      link.dataset.partId = missing.partId;
      link.setAttribute('aria-label', `定位并选择前置部件：${missing.nameZh}`);
      item.append(link);
      return item;
    });
    list.replaceChildren(...rows);
    list.dataset.locked = 'true';
  };

  let stepIds: readonly string[] = [];
  const renderEmpty = (): void => {
    if (stepIds.length) {
      const group = node('section', 'guided-parts');
      group.dataset.testid = 'guided-parts';
      group.append(node('h3', '', '本步部件 · 选择后暂停并定位'));
      for (const id of stepIds) {
        const part = manifest.parts.find((p) => p.partId === id);
        if (!part) continue;
        const button = node('button', '', part.nameZh);
        button.type = 'button';
        button.title = part.nameEn;
        button.append(node('span', '', id.replace(/^Z50II-/, '')));
        button.addEventListener('click', () => callbacks.onInspectStepPart?.(id));
        group.append(button);
      }
      content.className = 'inspector-content';
      content.replaceChildren(group);
      content.scrollTop = 0;
      return;
    }
    content.className = 'inspector-content inspector-empty';
    content.replaceChildren(
      node('span', 'inspector-glyph', '⌖'),
      node('p', 'inspector-empty-title', '等待选择部件'),
      node('p', 'inspector-empty-copy', 'PART INSPECTION READY'),
    );
  };
  const render = (partId: string | null): void => {
    currentPartId = partId;
    const model = partId ? createInspectorViewModel(manifest, currentAssemblyState, partId) : null;
    if (!model) {
      renderEmpty();
      return;
    }
    content.className = 'inspector-content inspector-detail';
    const identity = node('div', 'inspector-identity');
    const code = node('span', 'inspector-part-id', model.partId);
    const badge = node('span', 'reconstruction-badge', model.reconstructionLabel);
    identity.append(code, badge);
    const zh = node('h3', 'inspector-name-zh', model.nameZh);
    zh.dataset.testid = 'part-name-zh';
    const en = node('p', 'inspector-name-en', model.nameEn);
    const descriptionZh = node('p', 'inspector-description-zh', model.descriptionZh);
    const descriptionEn = node('p', 'inspector-description-en', model.descriptionEn);
    const metrics = node('dl', 'inspector-metrics');
    const lesson = node('div', 'part-lesson');
    const guide = node('button', 'inspector-action', '查看第 ' + String(model.step).padStart(2, '0') + ' 步');
    const practise = node('button', 'inspector-action', '单件练习');
    guide.type = practise.type = 'button';
    guide.dataset.testid = guide.dataset.action = 'part-guide';
    practise.dataset.testid = practise.dataset.action = 'part-practice';
    guide.title = '跳到轴向移出完成的时刻，继续播放可查看后续步骤';
    practise.title = '切换至自由拆解，重置进度并移开之前步骤的零件';
    lesson.append(guide, practise);
    const travel = node('dd', 'part-travel', model.travel);
    travel.dataset.testid = 'part-travel';
    travel.title = '从机背看向前方，教学行程不代表真实装配公差';
    metrics.append(node('dt', '', '示意行程'), travel);
    const progressTerm = node('dt', '', '拆解进度');
    const progressControl = node('dd', 'part-progress-control');
    progressControl.setAttribute('role', 'group');
    progressControl.setAttribute('aria-label', `${model.nameZh}拆解进度控制`);
    const progressInput = node('input', 'part-progress-range');
    progressInput.type = 'range';
    progressInput.min = '0';
    progressInput.max = '1000';
    progressInput.step = '1';
    progressInput.value = String(Math.round(model.progressValue * 1000));
    progressInput.dataset.progressInput = 'true';
    progressInput.dataset.testid = 'part-progress';
    progressInput.disabled = !freeMode;
    progressInput.setAttribute('aria-label', `${model.nameZh}拆解进度`);
    progressInput.setAttribute('aria-valuetext', model.progressLabel);
    const progressLive = node('output', 'part-progress-live', model.progressLabel);
    progressLive.dataset.testid = 'part-progress-live';
    progressLive.setAttribute('aria-live', 'polite');
    progressControl.append(progressInput, progressLive);
    metrics.append(progressTerm, progressControl);
    const dependencies = node('section', 'dependency-section');
    const dependencyTitle = node('h4', '', '前置依赖 / Dependencies');
    const dependencyList = node('ul', 'dependency-list');
    dependencyList.dataset.testid = 'dependency-warning';
    dependencies.append(dependencyTitle, dependencyList);
    const actions = node('div', 'inspector-actions');
    const actionDefinitions = [
      ['focus', '定位', '定位当前部件'],
      ['hide', '隐藏', '隐藏当前部件'],
      ['isolate', '隔离', '隔离显示当前部件'],
      ['transparency', '幽灵', '切换当前部件透明度'],
      ['undo-move', '撤销移动', '撤销上一次自由拆解移动'],
      ['reset-assembly', '重置总成', '将全部部件恢复到装配位置'],
      ['reset', '取消选择', '清除当前部件选择'],
    ] as const;
    for (const [action, label, ariaLabel] of actionDefinitions) {
      const button = node('button', 'inspector-action', label);
      button.type = 'button';
      button.dataset.action = action;
      if (action === 'undo-move' || action === 'reset-assembly') button.dataset.testid = action;
      if (action === 'hide') button.dataset.testid = 'hide-selected';
      if (action === 'isolate') button.dataset.testid = 'isolate-selected';
      if (action === 'transparency') button.dataset.testid = 'ghost-selected';
      button.setAttribute('aria-label', ariaLabel);
      actions.append(button);
    }
    content.replaceChildren(identity, zh, en, lesson, descriptionZh, descriptionEn, metrics, dependencies, actions);
    updateDependencyWarning();
  };
  const handleClick = (event: MouseEvent): void => {
    const action = event.target instanceof Element
      ? event.target.closest<HTMLElement>('[data-action]')?.dataset.action
      : undefined;
    if (!action) return;
    if (action === 'visibility-reset') {
      callbacks.onVisibilityReset();
      return;
    }
    if (action === 'cutaway-toggle') {
      cutawayEnabled = !cutawayEnabled;
      cutawayToggle.classList.toggle('is-active', cutawayEnabled);
      cutawayToggle.setAttribute('aria-pressed', String(cutawayEnabled));
      offsetText();
      callbacks.onCutawayToggle(cutawayEnabled);
      return;
    }
    if (action === 'camera-preset') {
      const preset = event.target instanceof Element
        ? event.target.closest<HTMLElement>('[data-preset]')?.dataset.preset
        : undefined;
      if (preset) callbacks.onCameraPreset(preset);
      return;
    }
    if (action === 'select-dependency') {
      const partId = event.target instanceof Element
        ? event.target.closest<HTMLElement>('[data-part-id]')?.dataset.partId
        : undefined;
      if (partId) callbacks.onSelectDependency(partId);
      return;
    }
    if (action === 'undo-move') {
      callbacks.onUndoMove();
      return;
    }
    if (action === 'reset-assembly') {
      callbacks.onResetAssembly();
      return;
    }
    if (action === 'reset') {
      callbacks.onResetSelection();
      return;
    }
    if (!currentPartId) return;
    if (action === 'part-guide' || action === 'part-practice') {
      if (cutawayEnabled) cutawayToggle.click();
      callbacks.onPartLesson?.(currentPartId, action === 'part-practice');
    }
    else if (action === 'focus') callbacks.onFocus(currentPartId);
    else if (action === 'hide') callbacks.onHide(currentPartId);
    else if (action === 'isolate') callbacks.onIsolate(currentPartId);
    else if (action === 'transparency') callbacks.onTransparency(currentPartId);
  };
  const progressInputFrom = (target: EventTarget | null): HTMLInputElement | null =>
    target instanceof HTMLInputElement && target.dataset.progressInput === 'true'
      ? target
      : null;
  const beginProgressGesture = (input: HTMLInputElement, pointerId: number | null): void => {
    if (!freeMode || !currentPartId || input.disabled || activeProgressGesture) return;
    const startProgress = currentAssemblyState.progress[currentPartId] ?? 0;
    activeProgressGesture = {
      partId: currentPartId,
      startProgress,
      pointerId,
      progress: startProgress,
    };
    callbacks.onProgressGesture(currentPartId, startProgress, 'begin');
  };
  const publishProgressPreview = (input: HTMLInputElement): void => {
    if (!freeMode || !currentPartId || input.disabled) return;
    beginProgressGesture(input, null);
    const gesture = activeProgressGesture;
    if (!gesture || gesture.partId !== currentPartId) return;
    const requestedProgress = Number(input.value) / 1000;
    callbacks.onProgressGesture(gesture.partId, requestedProgress, 'preview');
    gesture.progress = currentAssemblyState.progress[gesture.partId] ?? requestedProgress;
    input.value = String(Math.round(gesture.progress * 1000));
    const label = `${Math.round(gesture.progress * 100)}%`;
    input.setAttribute('aria-valuetext', label);
    const live = content.querySelector<HTMLOutputElement>('[data-testid="part-progress-live"]');
    if (live) {
      live.value = label;
      live.textContent = label;
    }
  };
  const commitProgressGesture = (): void => {
    const gesture = activeProgressGesture;
    if (!gesture) return;
    activeProgressGesture = null;
    callbacks.onProgressGesture(gesture.partId, gesture.progress, 'commit');
  };
  const cancelProgressGesture = (): void => {
    const gesture = activeProgressGesture;
    if (!gesture) return;
    activeProgressGesture = null;
    callbacks.onProgressGesture(gesture.partId, gesture.startProgress, 'cancel');
  };
  const handleInput = (event: Event): void => {
    if (event.target === cutawayOffset) {
      offsetText();
      callbacks.onCutawayOffset(Number(cutawayOffset.value));
      return;
    }
    const input = progressInputFrom(event.target);
    if (input) publishProgressPreview(input);
  };
  const handleChange = (event: Event): void => {
    if (event.target === cutawayAxis) {
      callbacks.onCutawayAxis(cutawayAxis.value as CutawayAxis);
      return;
    }
    if (event.target === lightingPreset) {
      callbacks.onLightingPreset(lightingPreset.value as LightingPreset);
      return;
    }
    if (progressInputFrom(event.target)) commitProgressGesture();
  };
  const handlePointerDown = (event: PointerEvent): void => {
    const input = progressInputFrom(event.target);
    if (input && event.button === 0 && event.isPrimary !== false) {
      beginProgressGesture(input, event.pointerId);
    }
  };
  const handlePointerUp = (event: PointerEvent): void => {
    if (activeProgressGesture?.pointerId === event.pointerId) commitProgressGesture();
  };
  const handlePointerCancel = (event: PointerEvent): void => {
    if (activeProgressGesture?.pointerId === event.pointerId) cancelProgressGesture();
  };
  const handleKeyDown = (event: KeyboardEvent): void => {
    const input = progressInputFrom(event.target);
    if (!input) return;
    if (event.key === 'Escape' && activeProgressGesture) {
      event.preventDefault();
      event.stopPropagation();
      cancelProgressGesture();
      return;
    }
    if ([
      'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown',
      'PageUp', 'PageDown', 'Home', 'End',
    ].includes(event.key)) beginProgressGesture(input, null);
  };
  const handleKeyUp = (event: KeyboardEvent): void => {
    if (progressInputFrom(event.target) && activeProgressGesture?.pointerId === null) {
      commitProgressGesture();
    }
  };
  const handleFocusOut = (event: FocusEvent): void => {
    if (progressInputFrom(event.target)) commitProgressGesture();
  };
  root.addEventListener('click', handleClick);
  root.addEventListener('input', handleInput);
  root.addEventListener('change', handleChange);
  root.addEventListener('pointerdown', handlePointerDown);
  root.addEventListener('pointerup', handlePointerUp);
  root.addEventListener('pointercancel', handlePointerCancel);
  root.addEventListener('keydown', handleKeyDown);
  root.addEventListener('keyup', handleKeyUp);
  root.addEventListener('focusout', handleFocusOut);
  renderEmpty();

  return {
    select: render,
    showStep(ids) {
      if (stepIds === ids || (!stepIds.length && !ids.length)) return;
      stepIds = ids;
      if (!currentPartId) renderEmpty();
    },
    updateAssemblyState(nextState) {
      currentAssemblyState = nextState;
      updateHinges(nextState);
      if (!currentPartId) return;
      updateProgressElements();
      updateDependencyWarning();
    },
    setHingeState(id, open) {
      const button = hingeButtons.get(id);
      if (!button) return;
      button.textContent = names[id][open ? 1 : 0];
      button.setAttribute('aria-pressed', String(open));
      button.classList.toggle('is-active', open);
      if (id === 'lcd' && !open) swivel.hidden = true;
    },
    setLcdAngle(value, ready) {
      swivel.hidden = !ready;
      if (!ready) return;
      const step = Math.round(value);
      angle.value = String(step);
      angle.setAttribute('aria-valuetext', `${step} 度`);
      degrees.textContent = `${step}°`;
      stops.forEach((button, stop) => {
        button.classList.toggle('is-active', stop === step);
        button.setAttribute('aria-pressed', String(stop === step));
      });
    },
    setFreeMode(enabled) {
      freeMode = enabled;
      if (!enabled) activeProgressGesture = null;
      const input = content.querySelector<HTMLInputElement>('[data-progress-input="true"]');
      if (input) input.disabled = !enabled;
    },
    abortProgressGesture() {
      activeProgressGesture = null;
    },
    setActionState(actionState) {
      const mappings = [
        ['hide', actionState.hidden],
        ['isolate', actionState.isolated],
        ['transparency', actionState.transparent],
      ] as const;
      for (const [action, active] of mappings) {
        const button = root.querySelector<HTMLButtonElement>(`[data-action="${action}"]`);
        button?.classList.toggle('is-active', active);
        button?.setAttribute('aria-pressed', String(active));
      }
    },
    dispose() {
      root.removeEventListener('click', handleClick);
      root.removeEventListener('input', handleInput);
      root.removeEventListener('change', handleChange);
      root.removeEventListener('pointerdown', handlePointerDown);
      root.removeEventListener('pointerup', handlePointerUp);
      root.removeEventListener('pointercancel', handlePointerCancel);
      root.removeEventListener('keydown', handleKeyDown);
      root.removeEventListener('keyup', handleKeyUp);
      root.removeEventListener('focusout', handleFocusOut);
      activeProgressGesture = null;
      compact?.removeEventListener('change', placeHinges);
      hinges.remove();
      root.remove();
    },
  };
}
