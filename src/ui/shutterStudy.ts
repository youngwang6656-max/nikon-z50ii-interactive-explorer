import type { ShutterStudy } from '../domain/manifest';

function stage(t: number): string {
  if (t <= 6 || t >= 151) return '静止取景';
  if (t < 25) return '前帘预闭合';
  if (t <= 39) return '前帘闭合';
  if (t < 50) return '前帘下行';
  if (t < 86) return '曝光狭缝';
  if (t < 93) return '后帘追随';
  if (t <= 106) return '后帘闭合';
  return '帘片复位';
}

export function mountShutterStudy(
  host: HTMLElement,
  spec: ShutterStudy,
  seek: (value: number, moving: boolean) => void,
) {
  const strip = document.createElement('section');
  strip.className = 'shutter-strip';
  strip.hidden = true;
  strip.setAttribute('aria-label', '机械快门原理演示');
  const last = spec.last - spec.first;
  const control = (id: string, label: string) => {
    const button = document.createElement('button');
    button.type = 'button';
    button.dataset.testid = 'shutter-' + id;
    button.textContent = label;
    button.className = 'inspector-action';
    return button;
  };
  const play = control('play','快门慢放');
  const slit = control('slit','看狭缝');
  const reset = control('reset','复位');
  const phase = document.createElement('output');
  phase.dataset.testid = 'shutter-phase';
  phase.className = 'shutter-phase';
  const range = document.createElement('input');
  range.className = 'shutter-range';
  range.type = 'range';
  range.min = '0';
  range.max = String(last);
  range.step = '1';
  range.dataset.testid = 'shutter-frame';
  range.setAttribute('aria-label', '机械快门演示帧');
  const label = document.createElement('span');
  label.className = 'shutter-caption';
  label.textContent = '焦平面快门 · 原理演示';
  strip.append(play, label, range, phase, slit, reset);
  host.append(strip);

  let animation: number | null = null;
  let at = 0;
  let locked = false;
  let running = false;
  let previous = 0;
  let cursor = 0;

  const refresh = () => {
    const value = locked ? '复装后可用' : stage(at);
    if (phase.textContent !== value) phase.textContent = value;
    const text = running ? '暂停慢放' : at && at < last ? '继续慢放' : '快门慢放';
    if (play.textContent !== text) play.textContent = text;
    play.setAttribute('aria-pressed', String(running));
    range.value = String(at);
    range.setAttribute('aria-valuetext', value + '，Blender 第 ' + (spec.first + at) + ' 帧');
    range.title = 'Blender · F' + (spec.first + at);
    strip.dataset.frame = String(spec.first + at);
  };
  const pause = () => {
    if (animation !== null) cancelAnimationFrame(animation);
    animation = null;
    running = false;
    previous = 0;
  };
  const display = (next: number) => {
    if (locked) return;
    at = Math.min(last, Math.max(0, Math.round(next)));
    if (at === last) pause();
    refresh();
    seek(at, running);
  };
  const tick = (time: number) => {
    if (!running) return;
    if (previous) cursor += Math.min(100, time - previous) * spec.fps / 1000;
    previous = time;
    if (Math.round(cursor) !== at) display(cursor);
    if (running) animation = requestAnimationFrame(tick);
  };
  const toggle = () => {
    if (running) {
      pause();
      refresh();
      return;
    }
    if (at >= last) display(0);
    cursor = at;
    running = true;
    refresh();
    animation = requestAnimationFrame(tick);
  };
  const jump = (frame: number) => { pause(); display(frame); };
  const stop = () => { if (running || at) jump(0); };
  const scrub = () => jump(Number(range.value));
  const reveal = () => jump(66);
  play.addEventListener('click', toggle);
  range.addEventListener('input', scrub);
  slit.addEventListener('click', reveal);
  reset.addEventListener('click', stop);
  refresh();
  return {
    stop,
    get frame() { return at; },
    setActive(show: boolean, disabled: boolean) {
      if (!show || disabled) stop();
      if (strip.hidden === show) strip.hidden = !show;
      if (locked === disabled) return;
      locked = disabled;
      for (const item of [play, range, slit, reset]) item.disabled = locked;
      refresh();
    },
    dispose() {
      pause();
      play.removeEventListener('click', toggle);
      range.removeEventListener('input', scrub);
      slit.removeEventListener('click', reveal);
      reset.removeEventListener('click', stop);
      strip.remove();
    },
  };
}
