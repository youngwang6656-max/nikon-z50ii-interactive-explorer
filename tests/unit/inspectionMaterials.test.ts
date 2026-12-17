import { Color, Group, Mesh, MeshPhysicalMaterial, MeshStandardMaterial, RingGeometry, Texture } from 'three';
import { describe, expect, it } from 'vitest';

import { calibrateInspectionMaterials } from '../../src/viewer/createRenderer';

describe('inspection material calibration', () => {
  it('orients the machined flange highlights around its bore without changing the shared screws', () => {
    const steel = new MeshPhysicalMaterial({ roughness: 0.22, metalness: 1 });
    steel.userData.materialRole = 'mount_metal';
    const flange = new Mesh(new RingGeometry(0.0275, 0.03274, 64), steel);
    flange.userData.partId = 'Z50II-03-001';
    const screw = new Mesh(undefined, steel);
    const assembly = new Group().add(screw, flange);
    calibrateInspectionMaterials(assembly);
    expect(flange.material).not.toBe(steel);
    expect(flange.material.anisotropy).toBeGreaterThan(0);
    expect(flange.material.color).toEqual(steel.color);
    expect(screw.material.anisotropy).toBe(0);
    const position = flange.geometry.getAttribute('position');
    const tangent = flange.geometry.getAttribute('tangent');
    expect(tangent.count).toEqual(position.count);
    for (let i = 0; i < position.count; i++) {
      const x = tangent.getX(i);
      const y = tangent.getY(i);
      expect(Math.hypot(x, y)).toBeCloseTo(1, 6);
      expect(x * position.getX(i) + y * position.getY(i)).toBeCloseTo(0, 6);
    }
    const calibrated = flange.material;
    calibrateInspectionMaterials(assembly);
    expect(flange.material).toBe(calibrated);
    expect(flange.geometry.getAttribute('tangent')).toBe(tangent);
  });

  it('filters oblique decals and surface relief within the hardware limit exactly once', () => {
    const decal = new Texture();
    const relief = new Texture();
    const coat = new MeshStandardMaterial({ map: decal, normalMap: relief });
    const mesh = new Mesh(undefined, coat);
    calibrateInspectionMaterials(mesh, 2);
    expect(decal.anisotropy).toBe(2);
    expect(relief.anisotropy).toBe(2);
    const version = relief.version;
    calibrateInspectionMaterials(mesh, 2);
    expect(relief.version).toBe(version);
    calibrateInspectionMaterials(mesh, 16);
    expect(decal.anisotropy).toBe(4);
  });

  it('preserves the exported sensor coating and adds angle-dependent thin film without a striped texture', () => {
    const sensor = new MeshPhysicalMaterial({
      color: new Color(0.018, 0.075, 0.09),
      metalness: 0.12,
      roughness: 0.055,
      clearcoat: 0.35,
      transmission: 0.12,
    });
    sensor.userData.materialRole = 'sensor_glass';
    const sourceColor = sensor.color.clone();
    const root = new Group();
    root.add(new Mesh(undefined, sensor), new Mesh(undefined, sensor));

    calibrateInspectionMaterials(root);
    calibrateInspectionMaterials(root);

    expect(sensor.color).toEqual(sourceColor);
    expect(sensor.map).toBeNull();
    expect(sensor.roughness).toBeLessThan(0.25);
    expect(sensor.clearcoat).toBeGreaterThan(0);
    expect(sensor.transmission).toBe(0);
    expect(sensor.iridescence).toBeGreaterThan(0);
    expect(sensor.iridescence).toBeLessThan(1);
    expect(sensor.iridescenceThicknessRange[1]).toBeCloseTo(420);
  });

  it.each(['sensor_glass', 'Z50II DX Sensor'])('retains maps on standard materials named %s', (name) => {
    const map = new Texture();
    const sensor = new MeshStandardMaterial({ color: 0x245b63, map, roughness: 0.055 });
    sensor.name = name;
    calibrateInspectionMaterials(new Mesh(undefined, sensor));
    expect(sensor.color.getHex()).toBe(0x245b63);
    expect(sensor.map).toBe(map);
    expect(sensor.roughness).toBeGreaterThan(0.055);
    expect(sensor.roughness).toBeLessThan(0.25);
  });

  it.each(['display_glass', 'flash_diffuser'])('renders %s as a coated surface without a second refraction scene', (role) => {
    const cover = new MeshPhysicalMaterial({
      color: 0x324652,
      metalness: 0.08,
      roughness: 0.07,
      clearcoat: 0.35,
      transmission: 0.12,
    });
    cover.userData.materialRole = role;
    const other = cover.clone();
    other.userData.materialRole = 'other';
    const root = new Group().add(new Mesh(undefined, cover), new Mesh(undefined, other));
    calibrateInspectionMaterials(root);
    expect(cover.transmission).toBe(0);
    expect(cover.clearcoat).toBe(other.clearcoat);
    expect(cover.color).toEqual(other.color);
    expect(cover.roughness).toBe(other.roughness);
    expect(other.transmission).toBe(0.12);
  });

  it.each(['mount_metal', 'brushed_shield', 'body_black'])('keeps authored PBR values intact for %s', (role) => {
    const material = new MeshStandardMaterial({
      color: 0xadb4bc,
      metalness: 0.9,
      roughness: 0.22,
      roughnessMap: new Texture(),
    });
    material.userData.materialRole = role;
    const root = new Mesh(undefined, material);
    const before = material.clone();
    calibrateInspectionMaterials(root);
    calibrateInspectionMaterials(root);
    expect(material.color).toEqual(before.color);
    expect(material.roughness).toBe(before.roughness);
    expect(material.roughnessMap).toBe(before.roughnessMap);
    expect(material.metalness).toBe(before.metalness);
    expect(material.envMapIntensity).toBe(before.envMapIntensity);
  });
});
