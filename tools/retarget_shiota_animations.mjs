import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import * as T from 'three';
import { FBXLoader } from 'three/examples/jsm/loaders/FBXLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const sourceFolder = path.join(root, 'примеры анимации');
const outputPath = path.resolve(process.argv[2] || path.join(root, 'assets', 'shiota-animations-mixamo.json'));

const clipsToBuild = [
  ['fastRun', 'Fast Run1.fbx'],
  ['landing', 'Hard Landing1.fbx'],
  ['jump', 'Running Jump1.fbx'],
];
const runtimeClipOrder = ['fastRun', 'falling', 'landing', 'flip', 'jump'];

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

  if (!json || !binary) throw new Error('Shiota.glb is missing a JSON or binary chunk');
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
  const jsonPadding = (4 - jsonBytes.length % 4) % 4;
  const binaryPadding = (4 - binary.length % 4) % 4;
  const jsonChunk = Buffer.concat([jsonBytes, Buffer.alloc(jsonPadding, 0x20)]);
  const binaryChunk = Buffer.concat([binary, Buffer.alloc(binaryPadding)]);
  const totalLength = 12 + 8 + jsonChunk.length + 8 + binaryChunk.length;
  const result = Buffer.alloc(totalLength);
  result.write('glTF', 0);
  result.writeUInt32LE(2, 4);
  result.writeUInt32LE(totalLength, 8);

  let cursor = 12;
  result.writeUInt32LE(jsonChunk.length, cursor);
  result.writeUInt32LE(0x4e4f534a, cursor + 4);
  jsonChunk.copy(result, cursor + 8);
  cursor += 8 + jsonChunk.length;
  result.writeUInt32LE(binaryChunk.length, cursor);
  result.writeUInt32LE(0x004e4942, cursor + 4);
  binaryChunk.copy(result, cursor + 8);
  return result;
}

function makeBoneMap() {
  const map = {
    J_Bip_C_Hips: 'mixamorigHips',
    J_Bip_C_Spine: 'mixamorigSpine',
    J_Bip_C_Chest: 'mixamorigSpine1',
    J_Bip_C_UpperChest: 'mixamorigSpine2',
    J_Bip_C_Neck: 'mixamorigNeck',
    J_Bip_C_Head: 'mixamorigHead',
  };
  for (const [side, mixamoSide] of [['L', 'Left'], ['R', 'Right']]) {
    map[`J_Bip_${side}_Shoulder`] = `mixamorig${mixamoSide}Shoulder`;
    map[`J_Bip_${side}_UpperArm`] = `mixamorig${mixamoSide}Arm`;
    map[`J_Bip_${side}_LowerArm`] = `mixamorig${mixamoSide}ForeArm`;
    map[`J_Bip_${side}_Hand`] = `mixamorig${mixamoSide}Hand`;
    map[`J_Bip_${side}_UpperLeg`] = `mixamorig${mixamoSide}UpLeg`;
    map[`J_Bip_${side}_LowerLeg`] = `mixamorig${mixamoSide}Leg`;
    map[`J_Bip_${side}_Foot`] = `mixamorig${mixamoSide}Foot`;
    map[`J_Bip_${side}_ToeBase`] = `mixamorig${mixamoSide}ToeBase`;

    for (const [targetFinger, sourceFinger] of [
      ['Thumb', 'Thumb'], ['Index', 'Index'], ['Middle', 'Middle'],
      ['Ring', 'Ring'], ['Little', 'Pinky'],
    ]) {
      for (let joint = 1; joint <= 3; joint++) {
        map[`J_Bip_${side}_${targetFinger}${joint}`] = `mixamorig${mixamoSide}Hand${sourceFinger}${joint}`;
      }
    }
  }
  return map;
}

function boneDepth(bone) {
  let depth = 0;
  for (let parent = bone.parent; parent?.isBone; parent = parent.parent) depth++;
  return depth;
}

function retargetClipFromRest(target, source, sourceSkeleton, sourceClip, names, id) {
  const fps = 30;
  const sourceBones = sourceSkeleton.bones;
  const targetBones = target.skeleton.bones;
  const sourceByName = new Map(sourceBones.map(bone => [bone.name, bone]));
  const targetOrder = [...targetBones].sort((a, b) => boneDepth(a) - boneDepth(b));
  const sourceHipName = names.J_Bip_C_Hips || 'J_Bip_C_Hips';
  const sourceHipTrack = sourceClip.tracks.find(track => track.name === `${sourceHipName}.position`);
  let sourceStartTime = 0;
  if (id === 'landing' && sourceHipTrack) {
    let lowestHip = Infinity;
    const size = sourceHipTrack.getValueSize();
    for (let frame = 0; frame < sourceHipTrack.times.length; frame++) {
      const y = sourceHipTrack.values[frame * size + 1];
      if (y < lowestHip) {
        lowestHip = y;
        sourceStartTime = sourceHipTrack.times[frame];
      }
    }
    sourceStartTime = Math.min(sourceStartTime, Math.max(0, sourceClip.duration - 2 / fps));
    console.log(`Landing contact pose starts at ${sourceStartTime.toFixed(2)} s in the FBX.`);
  }
  const availableDuration = Math.max(2 / fps, sourceClip.duration - sourceStartTime);
  const frameCount = Math.max(2, Math.round(availableDuration * fps));
  const times = Float32Array.from({ length: frameCount }, (_, frame) => frame / fps);

  source.updateMatrixWorld(true);
  const sourceRestWorld = new Map(sourceBones.map(bone => [
    bone.name,
    bone.getWorldQuaternion(new T.Quaternion()).clone(),
  ]));
  const sourceRestLocal = new Map(sourceBones.map(bone => [bone.name, bone.position.clone()]));
  const targetRestLocal = new Map(targetBones.map(bone => [bone.name, {
    position: bone.position.clone(),
    quaternion: bone.quaternion.clone(),
  }]));
  const targetRestWorld = new Map(targetBones.map(bone => [
    bone.name,
    bone.getWorldQuaternion(new T.Quaternion()).clone(),
  ]));
  const mapped = targetOrder.flatMap(bone => {
    const sourceName = names[bone.name] || bone.name;
    return sourceByName.has(sourceName)
      ? [{ bone, sourceName, values: new Float32Array(frameCount * 4) }]
      : [];
  });
  const mappedByName = new Map(mapped.map(entry => [entry.bone.name, entry]));
  const sourceHip = sourceByName.get(sourceHipName);
  const sourceHipSamples = sourceHip ? new Float32Array(frameCount) : null;
  const mixer = new T.AnimationMixer(source);
  mixer.clipAction(sourceClip).play();

  for (let frame = 0; frame < frameCount; frame++) {
    mixer.setTime(sourceStartTime + times[frame]);
    source.updateMatrixWorld(true);
    if (sourceHipSamples) sourceHipSamples[frame] = sourceHip.position.y;
    const sourceWorld = new Map(sourceBones.map(bone => [
      bone.name,
      bone.getWorldQuaternion(new T.Quaternion()).clone(),
    ]));
    const targetWorld = new Map();

    for (const bone of targetOrder) {
      const parent = bone.parent;
      const parentWorld = parent?.isBone
        ? targetWorld.get(parent.name)
        : parent?.getWorldQuaternion(new T.Quaternion()) || new T.Quaternion();
      const rest = targetRestLocal.get(bone.name);
      const entry = mappedByName.get(bone.name);
      let world;
      let local;

      if (entry) {
        const sourceDelta = sourceWorld.get(entry.sourceName).clone()
          .multiply(sourceRestWorld.get(entry.sourceName).clone().invert());
        world = sourceDelta.multiply(targetRestWorld.get(bone.name).clone()).normalize();
        local = parentWorld.clone().invert().multiply(world).normalize();
        local.toArray(entry.values, frame * 4);
      } else {
        local = rest.quaternion.clone();
        world = parentWorld.clone().multiply(local).normalize();
      }
      targetWorld.set(bone.name, world);
    }
  }

  mixer.uncacheAction(sourceClip);
  const tracks = mapped.map(({ bone, values }) => new T.QuaternionKeyframeTrack(
    `.bones[${bone.name}].quaternion`, times, values,
  ));
  const hip = target.skeleton.getBoneByName('J_Bip_C_Hips');
  if (hip) {
    const position = targetRestLocal.get(hip.name).position;
    const sourceHipRest = sourceRestLocal.get(sourceHipName);
    const hipScale = id === 'landing' && sourceHipRest && Math.abs(sourceHipRest.y) > 1e-4
      ? Math.abs(position.y / sourceHipRest.y)
      : 0;
    const values = new Float32Array(frameCount * 3);
    for (let frame = 0; frame < frameCount; frame++) {
      const offset = frame * 3;
      position.toArray(values, offset);
      if (id === 'landing' && sourceHipSamples && hipScale) {
        values[offset + 1] += (sourceHipSamples[frame] - sourceHipRest.y) * hipScale;
      }
    }
    tracks.push(new T.VectorKeyframeTrack(`.bones[${hip.name}].position`, times, values));
  }

  return new T.AnimationClip(id, -1, tracks);
}

function closeLoop(clip) {
  // Match the first and last key on each track so LoopRepeat crosses the seam without a pose pop.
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

function splitClipAt(clip, splitTime) {
  if (!(splitTime > 0 && splitTime < clip.duration)) throw new Error(`Cannot split ${clip.name} at ${splitTime}`);

  const firstTracks = [];
  const secondTracks = [];
  for (const sourceTrack of clip.tracks) {
    const valueSize = sourceTrack.getValueSize();
    const boundary = Array.from(sourceTrack.createInterpolant(
      new sourceTrack.values.constructor(valueSize),
    ).evaluate(splitTime));
    const beforeTimes = [];
    const beforeValues = [];
    const afterTimes = [0];
    const afterValues = [...boundary];

    for (let key = 0; key < sourceTrack.times.length; key++) {
      const time = sourceTrack.times[key];
      const start = key * valueSize;
      if (time < splitTime - 1e-6) {
        beforeTimes.push(time);
        beforeValues.push(...sourceTrack.values.slice(start, start + valueSize));
      } else if (time > splitTime + 1e-6) {
        afterTimes.push(time - splitTime);
        afterValues.push(...sourceTrack.values.slice(start, start + valueSize));
      }
    }

    beforeTimes.push(splitTime);
    beforeValues.push(...boundary);
    const firstTrack = sourceTrack.clone();
    firstTrack.times = new sourceTrack.times.constructor(beforeTimes);
    firstTrack.values = new sourceTrack.values.constructor(beforeValues);
    firstTracks.push(firstTrack);

    const secondTrack = sourceTrack.clone();
    secondTrack.times = new sourceTrack.times.constructor(afterTimes);
    secondTrack.values = new sourceTrack.values.constructor(afterValues);
    secondTracks.push(secondTrack);
  }

  return {
    first: new T.AnimationClip('jump', splitTime, firstTracks),
    second: new T.AnimationClip('falling', clip.duration - splitTime, secondTracks),
  };
}

async function main() {
  // Retargeting needs no pixels. Stub image loading for embedded FBX media in headless Node.
  globalThis.self = globalThis;
  globalThis.window ??= globalThis;
  globalThis.document ??= {
    createElementNS: () => ({
      addEventListener() {},
      removeEventListener() {},
      set src(_value) {},
    }),
  };
  const sourceGlb = await fs.readFile(path.join(root, 'assets', 'Shiota.glb'));
  const targetBytes = withoutImages(sourceGlb);
  const targetBuffer = targetBytes.buffer.slice(targetBytes.byteOffset, targetBytes.byteOffset + targetBytes.byteLength);
  const gltf = await new GLTFLoader().parseAsync(targetBuffer, '');
  const target = gltf.scene.getObjectByName('Body_(merged)') ?? gltf.scene.getObjectByProperty('isSkinnedMesh', true);
  if (!target?.skeleton) throw new Error('Could not find Shiota’s humanoid skeleton');
  gltf.scene.updateMatrixWorld(true);
  target.skeleton.pose();
  gltf.scene.updateMatrixWorld(true);

  const currentPack = JSON.parse(await fs.readFile(path.join(root, 'assets', 'shiota-animations.json'), 'utf8'));
  if (!currentPack.clips?.flip) throw new Error('The current runtime pack has no flip clip to preserve');
  const retargetedClips = {};
  const boneNames = makeBoneMap();
  const loader = new FBXLoader();

  for (const [id, filename] of clipsToBuild) {
    const input = await fs.readFile(path.join(sourceFolder, filename));
    const arrayBuffer = input.buffer.slice(input.byteOffset, input.byteOffset + input.byteLength);
    const source = loader.parse(arrayBuffer, '');
    const sourceMesh = source.getObjectByProperty('isSkinnedMesh', true);
    const sourceClip = source.animations.find(clip => clip.tracks.length > 0);
    if (!sourceMesh?.skeleton || !sourceClip) throw new Error(`${filename} has no usable Mixamo skeleton/animation`);

    // Bind FBX tracks on the hierarchy and retain the skeleton for rest-relative retargeting.
    source.skeleton = sourceMesh.skeleton;
    const clip = retargetClipFromRest(target, source, sourceMesh.skeleton, sourceClip, boneNames, id);
    if (id === 'fastRun') closeLoop(clip);
    clip.name = id;
    const stableIndex = runtimeClipOrder.indexOf(id) + 1;
    clip.uuid = `fb160000-0000-4000-8000-${String(stableIndex).padStart(12, '0')}`;
    if (!clip.tracks.length) throw new Error(`${filename} did not map to Shiota’s skeleton`);

    if (id === 'jump') {
      const { first, second } = splitClipAt(clip, clip.duration * 0.5);
      first.uuid = `fb160000-0000-4000-8000-${String(runtimeClipOrder.indexOf('jump') + 1).padStart(12, '0')}`;
      second.uuid = `fb160000-0000-4000-8000-${String(runtimeClipOrder.indexOf('falling') + 1).padStart(12, '0')}`;
      retargetedClips.jump = first.toJSON();
      retargetedClips.falling = second.toJSON();
      console.log(`${filename}: ${clip.tracks.length} mapped tracks; split into jump ${first.duration.toFixed(2)} s and falling ${second.duration.toFixed(2)} s`);
    } else {
      retargetedClips[id] = clip.toJSON();
      console.log(`${filename}: ${clip.tracks.length} mapped tracks, ${clip.duration.toFixed(2)} s`);
    }
  }

  const clips = Object.fromEntries(runtimeClipOrder.map(id => [
    id,
    id === 'flip' ? currentPack.clips.flip : retargetedClips[id],
  ]));
  const output = {
    format: 'three-animation-clips',
    version: 1,
    sourceModel: 'assets/Shiota.glb',
    retargetedFrom: 'User-authored FBX actions converted as bind-relative world-space pose deltas; falling is the second half of the regular jump; landing trimmed to contact with vertical hip motion preserved; existing Blender flip retained',
    clips,
  };
  await fs.writeFile(outputPath, JSON.stringify(output));
  console.log(`Wrote ${path.relative(root, outputPath)} (${(Buffer.byteLength(JSON.stringify(output)) / 1024).toFixed(1)} KiB)`);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
