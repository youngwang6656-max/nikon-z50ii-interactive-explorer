export type Vec3 = readonly [number, number, number];
export type QualityLevel = 'high' | 'low';

export interface ModuleManifest {
  moduleId: string;
  nameZh: string;
  nameEn: string;
  urls: Record<QualityLevel, string>;
  preload: boolean;
}

export interface PartManifest {
  partId: string;
  moduleId: string;
  parentId: string | null;
  nameZh: string;
  nameEn: string;
  descriptionZh: string;
  descriptionEn: string;
  step: number;
  explodeAxis: Vec3;
  explodeDistance: number;
  presentationOffset?: Vec3;
  presentationPath?: Vec3[];
  dependsOn: string[];
  isReferenceGeometry: boolean;
}

export interface DisassemblyStep {
  step: number;
  titleZh: string;
  titleEn: string;
  partIds: string[];
  cameraPreset: string;
}

export const HINGE_IDS = ['lcd', 'flash', 'ports', 'battery'] as const;
export type HingeId = typeof HINGE_IDS[number];

export interface Swivel {
  origin: Vec3;
  axis: Vec3;
  rangeDeg: readonly [number,number];
  partIds: string[];
}

export interface Articulation {
  swivel?: Swivel;
  id: HingeId;
  origin: Vec3;
  axis: Vec3;
  angleDeg: number;
  partIds: string[];
}

export interface ShutterStudy {
  first: number;
  last: number;
  fps: number;
  curtainIds: readonly [string, string];
  stops: readonly Vec3[];
  profilesMm: readonly Vec3[];
}

export interface AssemblyManifest {
  schemaVersion: 1;
  product: { name: 'Nikon Z50II'; disclaimerZh: string; disclaimerEn: string };
  modules: ModuleManifest[];
  parts: PartManifest[];
  steps: DisassemblyStep[];
  articulations?: Articulation[];
  shutterStudy?: ShutterStudy;
}

export interface ValidationIssue {
  code: 'shape' | 'duplicate-id' | 'missing-dependency' | 'non-unit-axis' | 'dependency-cycle';
  path: string;
  message: string;
}

type ManifestRecord = Record<string, unknown>;

const isRecord = (value: unknown): value is ManifestRecord =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const isFiniteNumber = (value: unknown): value is number =>
  typeof value === 'number' && Number.isFinite(value);

const isVector = (value: unknown): value is Vec3 =>
  Array.isArray(value) && value.length === 3 && value.every(isFiniteNumber);

const isInteger = (value: unknown): value is number =>
  isFiniteNumber(value) && Number.isInteger(value);

const isStringArray = (value: unknown): value is string[] =>
  Array.isArray(value) && value.every((item) => typeof item === 'string');

export function validateManifest(raw: unknown): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const addIssue = (code: ValidationIssue['code'], path: string, message: string): void => {
    issues.push({ code, path, message });
  };
  const requireString = (value: unknown, path: string): value is string => {
    if (typeof value !== 'string') addIssue('shape', path, 'must be a string');
    return typeof value === 'string';
  };
  const requireBoolean = (value: unknown, path: string): value is boolean => {
    if (typeof value !== 'boolean') addIssue('shape', path, 'must be a boolean');
    return typeof value === 'boolean';
  };
  const requireArray = (value: unknown, path: string): value is unknown[] => {
    if (!Array.isArray(value)) addIssue('shape', path, 'must be an array');
    return Array.isArray(value);
  };

  if (!isRecord(raw)) {
    addIssue('shape', '$', 'manifest must be an object');
    return issues;
  }

  if (raw.schemaVersion !== 1) addIssue('shape', 'schemaVersion', 'must equal 1');

  if (!isRecord(raw.product)) {
    addIssue('shape', 'product', 'must be an object');
  } else {
    if (raw.product.name !== 'Nikon Z50II') addIssue('shape', 'product.name', 'must equal Nikon Z50II');
    requireString(raw.product.disclaimerZh, 'product.disclaimerZh');
    requireString(raw.product.disclaimerEn, 'product.disclaimerEn');
  }

  const modules = requireArray(raw.modules, 'modules') ? raw.modules : [];
  const parts = requireArray(raw.parts, 'parts') ? raw.parts : [];
  const steps = requireArray(raw.steps, 'steps') ? raw.steps : [];
  const moduleIds = new Set<string>();
  const partIds = new Set<string>();
  const partRecords: Array<{ path: string; value: ManifestRecord }> = [];

  modules.forEach((module, index) => {
    const path = `modules[${index}]`;
    if (!isRecord(module)) {
      addIssue('shape', path, 'must be an object');
      return;
    }
    if (requireString(module.moduleId, `${path}.moduleId`)) {
      if (moduleIds.has(module.moduleId)) addIssue('duplicate-id', `${path}.moduleId`, `duplicate ID ${module.moduleId}`);
      moduleIds.add(module.moduleId);
    }
    requireString(module.nameZh, `${path}.nameZh`);
    requireString(module.nameEn, `${path}.nameEn`);
    requireBoolean(module.preload, `${path}.preload`);
    if (!isRecord(module.urls)) {
      addIssue('shape', `${path}.urls`, 'must be an object');
    } else {
      requireString(module.urls.high, `${path}.urls.high`);
      requireString(module.urls.low, `${path}.urls.low`);
    }
  });

  parts.forEach((part, index) => {
    const path = `parts[${index}]`;
    if (!isRecord(part)) {
      addIssue('shape', path, 'must be an object');
      return;
    }
    partRecords.push({ path, value: part });
    if (requireString(part.partId, `${path}.partId`)) {
      if (partIds.has(part.partId)) addIssue('duplicate-id', `${path}.partId`, `duplicate ID ${part.partId}`);
      partIds.add(part.partId);
    }
    requireString(part.moduleId, `${path}.moduleId`);
    if (part.parentId !== null) requireString(part.parentId, `${path}.parentId`);
    requireString(part.nameZh, `${path}.nameZh`);
    requireString(part.nameEn, `${path}.nameEn`);
    requireString(part.descriptionZh, `${path}.descriptionZh`);
    requireString(part.descriptionEn, `${path}.descriptionEn`);
    if (!isInteger(part.step)) addIssue('shape', `${path}.step`, 'must be an integer');
    if (!isFiniteNumber(part.explodeDistance)) addIssue('shape', `${path}.explodeDistance`, 'must be a finite number');
    requireBoolean(part.isReferenceGeometry, `${path}.isReferenceGeometry`);
    if (!isStringArray(part.dependsOn)) addIssue('shape', `${path}.dependsOn`, 'must be an array of strings');

    if (part.presentationOffset !== undefined && !isVector(part.presentationOffset)) {
      addIssue('shape', `${path}.presentationOffset`, 'must be a three-element numeric vector');
    }
    if (part.presentationPath !== undefined && (!isVector(part.presentationOffset)
      || !Array.isArray(part.presentationPath) || !part.presentationPath.every(isVector))) {
      addIssue('shape', `${path}.presentationPath`, 'invalid intermediate displacement');
    }
    if (!isVector(part.explodeAxis)) {
      addIssue('shape', `${path}.explodeAxis`, 'must be a three-element numeric vector');
    } else {
      const [x, y, z] = part.explodeAxis;
      const length = Math.hypot(x!, y!, z!);
      if (Math.abs(length - 1) > 1e-4) addIssue('non-unit-axis', `${path}.explodeAxis`, 'must have unit length');
    }
  });

  if (raw.articulations !== undefined && requireArray(raw.articulations, 'articulations')) {
    const usedHinges = new Set<string>();
    const hingedParts = new Set<string>();
    raw.articulations.forEach((joint, i) => {
      const path = `articulations[${i}]`;
      if (!isRecord(joint) || !HINGE_IDS.some((id) => id === joint.id)
        || typeof joint.id !== 'string' || !isVector(joint.origin) || !isVector(joint.axis)
        || !isFiniteNumber(joint.angleDeg) || Math.abs(joint.angleDeg) > 180
        || !isStringArray(joint.partIds) || !joint.partIds.length) {
        addIssue('shape', path, 'invalid hinge, travel or part list');
        return;
      }
      if (Math.abs(Math.hypot(...joint.axis) - 1) > 1e-4) {
        addIssue('non-unit-axis', path, 'hinge axis must have unit length');
      }
      if (joint.swivel !== undefined) {
        const swivel = joint.swivel;
        const members = new Set(joint.partIds);
        const primary = joint.axis;
        if (joint.id !== 'lcd' || !isRecord(swivel) || !isVector(swivel.origin) || !isVector(swivel.axis)
          || Math.abs(Math.hypot(...swivel.axis) - 1) > 1e-4
          || Math.abs(swivel.axis.reduce((n,x,i) => n + x * primary[i]!, 0)) > 1e-4
          || !Array.isArray(swivel.rangeDeg) || swivel.rangeDeg.length !== 2
          || !swivel.rangeDeg.every(isFiniteNumber) || swivel.rangeDeg[0] !== -90 || swivel.rangeDeg[1] !== 180
          || !isStringArray(swivel.partIds) || !swivel.partIds.length
          || new Set(swivel.partIds).size !== swivel.partIds.length
          || swivel.partIds.some((id) => !members.has(id))) {
          addIssue('shape', path + '.swivel', 'invalid swivel, range or members');
        }
      }
      if (usedHinges.has(joint.id)) addIssue('duplicate-id', path, 'repeated hinge');
      usedHinges.add(joint.id);
      for (const id of joint.partIds) {
        if (!partIds.has(id)) addIssue('shape', path, `unknown hinge member ${id}`);
        if (hingedParts.has(id)) addIssue('duplicate-id', path, `repeated hinge member ${id}`);
        hingedParts.add(id);
      }
    });
  }

  if (raw.shutterStudy !== undefined) {
    const model = raw.shutterStudy;
    if (!isRecord(model) || !isInteger(model.first) || !isInteger(model.last)
      || model.last <= model.first || !isInteger(model.fps) || model.fps <= 0
      || !isStringArray(model.curtainIds) || model.curtainIds.length !== 2
      || new Set(model.curtainIds).size !== 2 || model.curtainIds.some((id) => !partIds.has(id))
      || !Array.isArray(model.profilesMm) || model.profilesMm.length !== 7
      || !model.profilesMm.every(isVector) || !Array.isArray(model.stops) || model.stops.length < 2
      || !model.stops.every(isVector)
      || model.stops[0]![0] !== 0 || model.stops.at(-1)![0] !== model.last - model.first
      || model.stops.some(([frame,a,b], i, rows) => !isInteger(frame) || (i > 0 && rows[i-1]![0] >= frame)
        || Math.min(a,b) < 0 || Math.max(a,b) > 2)) {
      addIssue('shape', 'shutterStudy', 'invalid shutter blade, part, frame or travel profile');
    }
  }

  const stepNumbers = new Set<number>();
  steps.forEach((step, index) => {
    const path = `steps[${index}]`;
    if (!isRecord(step)) {
      addIssue('shape', path, 'must be an object');
      return;
    }
    if (!isInteger(step.step)) addIssue('shape', `${path}.step`, 'must be an integer');
    else stepNumbers.add(step.step);
    requireString(step.titleZh, `${path}.titleZh`);
    requireString(step.titleEn, `${path}.titleEn`);
    requireString(step.cameraPreset, `${path}.cameraPreset`);
    if (!isStringArray(step.partIds)) addIssue('shape', `${path}.partIds`, 'must be an array of strings');
  });

  partRecords.forEach(({ path, value: part }) => {
    if (typeof part.moduleId === 'string' && !moduleIds.has(part.moduleId)) {
      addIssue('shape', `${path}.moduleId`, `references unknown module ${part.moduleId}`);
    }
    if (typeof part.parentId === 'string' && !partIds.has(part.parentId)) {
      addIssue('shape', `${path}.parentId`, `references unknown part ${part.parentId}`);
    }
    if (isInteger(part.step) && !stepNumbers.has(part.step)) {
      addIssue('shape', `${path}.step`, `references missing step ${part.step}`);
    }
    if (isStringArray(part.dependsOn)) {
      part.dependsOn.forEach((dependency, dependencyIndex) => {
        if (!partIds.has(dependency)) {
          addIssue('missing-dependency', `${path}.dependsOn[${dependencyIndex}]`, `references unknown part ${dependency}`);
        }
      });
    }
  });

  steps.forEach((step, index) => {
    if (!isRecord(step) || !isStringArray(step.partIds)) return;
    step.partIds.forEach((partId, partIndex) => {
      if (!partIds.has(partId)) addIssue('shape', `steps[${index}].partIds[${partIndex}]`, `references unknown part ${partId}`);
    });
  });

  const dependencies = new Map<string, string[]>();
  partRecords.forEach(({ value: part }) => {
    if (typeof part.partId === 'string' && isStringArray(part.dependsOn)) {
      dependencies.set(part.partId, part.dependsOn.filter((dependency) => partIds.has(dependency)));
    }
  });
  const visiting = new Set<string>();
  const visited = new Set<string>();
  const visit = (partId: string): void => {
    if (visited.has(partId)) return;
    if (visiting.has(partId)) {
      addIssue('dependency-cycle', 'parts', `dependency cycle includes ${partId}`);
      return;
    }
    visiting.add(partId);
    dependencies.get(partId)?.forEach(visit);
    visiting.delete(partId);
    visited.add(partId);
  };
  dependencies.forEach((_, partId) => visit(partId));

  return issues;
}

export function parseManifest(raw: unknown): AssemblyManifest {
  const issues = validateManifest(raw);
  if (issues.length > 0) throw new Error(issues.map((issue) => issue.message).join('\n'));
  return raw as AssemblyManifest;
}
