import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as T from 'three';
import { GLTFLoader } from '../assets/GLTFLoader.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sourcePath = path.resolve(process.argv[2] || '/tmp/shiota-animation-source.glb');
const outputPath = path.resolve(process.argv[3] || path.join(root, 'assets', 'shiota-animations.json'));
const animationIds = new Map([
  ['Fast Run', 'fastRun'],
  ['Falling Idle', 'falling'],
  ['Running Jump', 'jump'],
  ['Running Forward Flip', 'flip'],
  ['Hard Landing', 'landing'],
]);

function withoutImages(glb) {
  let offset = 12;
  let json;
  let binary;
  while (offset < glb.length) {
    const length = glb.readUInt32LE(offset);
    const type = glb.readUInt32LE(offset + 4);
    offset += 8;
    const chunk = glb.subarray(offset, offset + length);
    offset += length;
    if (type === 0x4e4f534a) json = JSON.parse(chunk.toString('utf8'));
    if (type === 0x004e4942) binary = chunk;
  }
  if (!json || !binary) throw new Error('Blender export is missing a GLB JSON or binary chunk');
  for (const mesh of json.meshes ?? []) {
    for (const primitive of mesh.primitives ?? []) delete primitive.material;
  }
  delete json.materials;
  delete json.textures;
  delete json.images;
  delete json.samplers;
  if (json.extensionsUsed) json.extensionsUsed = json.extensionsUsed.filter(name => !name.startsWith('KHR_materials_'));
  if (json.extensionsRequired) json.extensionsRequired = json.extensionsRequired.filter(name => !name.startsWith('KHR_materials_'));

  const jsonBytes = Buffer.from(JSON.stringify(json));
  const jsonChunk = Buffer.concat([jsonBytes, Buffer.alloc((4 - jsonBytes.length % 4) % 4, 0x20)]);
  const binaryChunk = Buffer.concat([binary, Buffer.alloc((4 - binary.length % 4) % 4)]);
  const totalLength = 12 + 8 + jsonChunk.length + 8 + binaryChunk.length;
  const result = Buffer.alloc(totalLength);
  result.write('glTF', 0);
  result.writeUInt32LE(2, 4);
  result.writeUInt32LE(totalLength, 8);
  result.writeUInt32LE(jsonChunk.length, 12);
  result.writeUInt32LE(0x4e4f534a, 16);
  jsonChunk.copy(result, 20);
  const binaryOffset = 20 + jsonChunk.length;
  result.writeUInt32LE(binaryChunk.length, binaryOffset);
  result.writeUInt32LE(0x004e4942, binaryOffset + 4);
  binaryChunk.copy(result, binaryOffset + 8);
  return result;
}

function isDynamic(track, tolerance = 1e-5) {
  const size = track.getValueSize();
  const first = track.values.subarray(0, size);
  for (let frame = 1; frame < track.times.length; frame++) {
    const offset = frame * size;
    for (let component = 0; component < size; component++) {
      if (Math.abs(track.values[offset + component] - first[component]) > tolerance) return true;
    }
  }
  return false;
}

function closeLoop(clip) {
  for (const track of clip.tracks) {
    if (track.times.length < 2 || Math.abs(track.times[0]) > 1e-5
      || Math.abs(track.times.at(-1) - clip.duration) > 1e-5) continue;
    const size = track.getValueSize();
    const end = track.values.length - size;
    if (track.ValueTypeName === 'quaternion') {
      const midpoint = new T.Quaternion().fromArray(track.values, 0)
        .slerp(new T.Quaternion().fromArray(track.values, end), 0.5).normalize();
      midpoint.toArray(track.values, 0);
      midpoint.toArray(track.values, end);
    } else {
      for (let component = 0; component < size; component++) {
        const midpoint = (track.values[component] + track.values[end + component]) * 0.5;
        track.values[component] = midpoint;
        track.values[end + component] = midpoint;
      }
    }
  }
}

async function main() {
  globalThis.self = globalThis;
  const raw = await fs.readFile(sourcePath);
  const bytes = withoutImages(raw);
  const buffer = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength);
  const gltf = await new GLTFLoader().parseAsync(buffer, '');
  const mesh = gltf.scene.getObjectByProperty('isSkinnedMesh', true);
  const boneNames = new Set(mesh?.skeleton?.bones.map(bone => bone.name) ?? []);
  if (!boneNames.has('J_Bip_C_Hips')) throw new Error('Blender export is missing Shiota’s J_Bip skeleton');

  const clips = {};
  for (const [sourceName, id] of animationIds) {
    const source = gltf.animations.find(clip => clip.name === sourceName);
    if (!source) throw new Error(`Blender export is missing the ${sourceName} action`);
    const clip = source.clone();
    clip.tracks = clip.tracks.filter(track => {
      const match = /^(.*)\.(position|quaternion|scale)$/.exec(track.name);
      if (!match || !boneNames.has(match[1]) || match[2] === 'scale' || !isDynamic(track)) return false;
      if (match[2] === 'position' && !['Root', 'J_Bip_C_Hips'].includes(match[1])) return false;
      track.name = `.bones[${match[1]}].${match[2]}`;
      return true;
    });
    if (!clip.tracks.length) throw new Error(`${sourceName} produced no animated Shiota bones`);
    clip.name = id;
    const stableIndex = [...animationIds.values()].indexOf(id) + 1;
    clip.uuid = `b1e4d4a0-0000-4000-8000-${String(stableIndex).padStart(12, '0')}`;
    if (id === 'fastRun') closeLoop(clip);
    clips[id] = clip.toJSON();
    console.log(`${sourceName} -> ${id}: ${clip.tracks.length} animated tracks, ${clip.duration.toFixed(3)} s`);
  }

  const output = {
    format: 'three-animation-clips',
    version: 1,
    sourceModel: 'assets/Shiota.glb',
    authoring: 'Hand-keyed in Blender on the Shiota VRoid J_Bip rig',
    clips,
  };
  await fs.mkdir(path.dirname(outputPath), { recursive: true });
  await fs.writeFile(outputPath, JSON.stringify(output));
  console.log(`Wrote ${path.relative(root, outputPath)} (${(Buffer.byteLength(JSON.stringify(output)) / 1024).toFixed(1)} KiB)`);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
