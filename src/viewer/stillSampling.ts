import {
  HalfFloatType, PerspectiveCamera, ShaderMaterial, WebGLRenderer, WebGLRenderTarget,
} from 'three';
import { FullScreenQuad } from 'three/examples/jsm/postprocessing/Pass.js';
import { OutputPass } from 'three/examples/jsm/postprocessing/OutputPass.js';
import type { QualityLevel } from '../domain/manifest';

// Pixel offsets in symmetric pairs. Even a partially refined image remains
// centered. The camera stays unchanged for ray casting, framing and dragging.
export const stillOffsets = [
  [0, 0], [-3/8, 1/8], [3/8, -1/8], [1/8, 3/8], [-1/8, -3/8],
  [3/8, 3/8], [-3/8, -3/8], [3/16, -3/16], [-3/16, 3/16],
] as const;

export function sampleCount(quality: QualityLevel, width: number, height: number): number {
  const pixels = width * height;
  if (quality !== 'high' || pixels * 8 > 20 * 1024 * 1024) return 0;
  return pixels > 1_200_000 ? 5 : stillOffsets.length;
}

export function sampleProjection(
  camera: PerspectiveCamera, width: number, height: number, index: number, draw: () => void,
): void {
  const offset = stillOffsets[index];
  if (index <= 0 || !offset) return draw();
  const p = camera.projectionMatrix;
  const before = p.clone();
  const inverse = camera.projectionMatrixInverse.clone();
  try {
    p.elements[8] += 2 * offset[0] / width;
    p.elements[9] += 2 * offset[1] / height;
    camera.projectionMatrixInverse.copy(p).invert();
    draw();
  } finally {
    p.copy(before);
    camera.projectionMatrixInverse.copy(inverse);
  }
}

// Add the current sample to a running linear-light mean before AgX and sRGB.
// A single half-float color target is sufficient because the previous mean
// is the destination term of normal alpha blending. No depth or MSAA history.
export class StudioOutputPass extends OutputPass {
  sample = -1;
  private readonly mean = new WebGLRenderTarget(1, 1, { type: HalfFloatType, depthBuffer: false });
  private readonly blend = new ShaderMaterial({
    name: 'StudioStillAverage',
    transparent: true, depthTest: false, depthWrite: false, toneMapped: false,
    uniforms: { frame: { value: null }, weight: { value: 1 } },
    vertexShader: 'varying vec2 coord; void main() { coord = uv; gl_Position = vec4(position.xy, 0., 1.); }',
    fragmentShader: 'uniform sampler2D frame; uniform float weight; varying vec2 coord;' +
      'void main() { gl_FragColor = vec4(texture2D(frame, coord).rgb, weight); }',
  });
  private readonly quad = new FullScreenQuad(this.blend);

  override render(
    renderer: WebGLRenderer, write: WebGLRenderTarget, read: WebGLRenderTarget,
    delta: number, mask: boolean,
  ): void {
    if (this.sample < 0) return super.render(renderer, write, read, delta, mask);
    this.mean.setSize(read.width, read.height);
    this.blend.uniforms.frame!.value = read.texture;
    this.blend.uniforms.weight!.value = 1 / (1 + this.sample);
    const clear = renderer.autoClear;
    try {
      renderer.setRenderTarget(this.mean);
      renderer.autoClear = false;
      this.quad.render(renderer);
    } finally {
      renderer.autoClear = clear;
    }
    super.render(renderer, write, this.mean, delta, mask);
  }

  override setSize(width: number, height: number): void {
    if (width !== this.mean.width || height !== this.mean.height) this.mean.setSize(1, 1);
  }

  override dispose(): void {
    this.mean.dispose();
    this.quad.dispose();
    this.blend.dispose();
    super.dispose();
  }
}
