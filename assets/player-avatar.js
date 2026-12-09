import * as T from 'three';
import { GLTFLoader } from './GLTFLoader.js';
import { clone as cloneSkinnedRig } from './three-addons/SkeletonUtils.js';

const MIN_LANDING_FALL_HEIGHT = 10; // World units are metres.

export function createAvatar(world) {
  const pivot = new T.Group();
  const orientation = new T.Group();
  const body = new T.Group();
  const joints = new Map();
  pivot.add(orientation);
  orientation.add(body);
  world.add(pivot);
  pivot.visible = false;

  const names = {
    Pelvis: 'J_Bip_C_Hips',
    Spine: 'J_Bip_C_Spine',
    Chest: 'J_Bip_C_Chest',
    Neck: 'J_Bip_C_Neck',
    Head: 'J_Bip_C_Head',
  };
  for (const side of ['L', 'R']) {
    for (const [name, bone] of Object.entries({
      Thigh: 'UpperLeg',
      Shin: 'LowerLeg',
      Foot: 'Foot',
      Clavicle: 'Shoulder',
      UpperArm: 'UpperArm',
      Forearm: 'LowerArm',
    })) names[`${name}.${side}`] = `J_Bip_${side}_${bone}`;
  }

  let loaded = false;
  let failed = false;
  let disposed = false;
  let motionMixer = null;
  let motionActions = new Map();
  let motionBones = [];
  let currentMotion = null;
  let motionBlend = 0;
  let airSequence = null;
  let airSequenceFinished = true;
  let landingSequence = false;
  let landingSequenceFinished = true;

  const loader = new GLTFLoader();
  const source = new URL('./Shiota-preview.glb?v=1', import.meta.url);

  function setMotion(name, restart = false, fadeDuration = 0.22) {
    const next = name ? motionActions.get(name) : null;
    if (name && !next) return;
    if (name === currentMotion && !restart) return;

    const previous = currentMotion ? motionActions.get(currentMotion) : null;
    if (next) {
      next.reset();
      next.setEffectiveTimeScale(name === 'landing' ? 1.18 : 1);
      next.setEffectiveWeight(1);
      next.play();
      if (previous && previous !== next) previous.crossFadeTo(next, fadeDuration, false);
      else next.fadeIn(name === 'landing' ? Math.min(fadeDuration, 0.08) : 0.18);
    } else if (previous) {
      previous.fadeOut(fadeDuration);
    }
    currentMotion = name || null;
  }

  function prepareMotionRig(scene, serialized) {
    const originalMesh = scene.getObjectByProperty('isSkinnedMesh', true);
    if (!originalMesh?.skeleton) throw new Error('Shiota: skeleton is missing');

    const motionRig = cloneSkinnedRig(scene);
    const motionMesh = motionRig.getObjectByProperty('isSkinnedMesh', true);
    if (!motionMesh?.skeleton) throw new Error('Shiota: animation rig could not be cloned');

    motionBones = originalMesh.skeleton.bones.map((real, index) => ({
      real,
      animated: motionMesh.skeleton.bones[index],
    })).filter(pair => pair.animated && pair.real.name === pair.animated.name);

    motionMixer = new T.AnimationMixer(motionMesh);
    motionMixer.timeScale = 0.5625; // 25% slower than the previous 0.75 setting.
    motionActions = new Map();
    for (const [name, data] of Object.entries(serialized.clips || {})) {
      const clip = T.AnimationClip.parse(data);
      clip.name = name;
      const action = motionMixer.clipAction(clip);
      const looping = name === 'fastRun' || name === 'falling' || name === 'walk';
      action.setLoop(looping ? T.LoopRepeat : T.LoopOnce, looping ? Infinity : 1);
      action.clampWhenFinished = !looping;
      motionActions.set(name, action);
    }

    motionMixer.addEventListener('finished', event => {
      if (event.action === motionActions.get(airSequence)) airSequenceFinished = true;
      if (event.action === motionActions.get('landing') && landingSequence) landingSequenceFinished = true;
    });
  }

  async function loadMotionClips(scene) {
    try {
      const response = await fetch(new URL('./shiota-animations.json?v=shiota-user-fbx-12', import.meta.url));
      if (!response.ok) throw new Error(`Animation pack: HTTP ${response.status}`);
      const data = await response.json();
      if (disposed) return;
      if (data.format !== 'three-animation-clips' || data.version !== 1) throw new Error('Unsupported animation pack');
      prepareMotionRig(scene, data);
    } catch (error) {
      if (!disposed) console.warn('Анимации Shiota не загрузились; используем процедурные движения', error);
    }
  }

  const done = ({ scene }) => {
    if (disposed) return;
    scene.rotation.y = Math.PI;
    scene.updateMatrixWorld(true);
    const bounds = new T.Box3().setFromObject(scene, true);
    const height = bounds.max.y - bounds.min.y;
    const scale = 1.75 / Math.max(0.5, height);
    scene.scale.setScalar(scale);
    scene.position.y = -bounds.min.y * scale;
    body.add(scene);

    for (const [name, bone] of Object.entries(names)) {
      const object = scene.getObjectByName(bone);
      if (object) {
        const z = name.startsWith('UpperArm') ? (name.endsWith('.L') ? -1.33 : 1.33) : 0;
        joints.set(name, { object, rest: object.quaternion.clone(), rot: new T.Vector3(0, 0, z) });
        object.rotateZ(z);
      }
    }
    scene.traverse(object => {
      if (object.isSkinnedMesh) object.frustumCulled = false;
    });
    loaded = true;
    void loadMotionClips(scene);
  };

  async function loadPreview() {
    const parts = await Promise.all([0, 1, 2, 3].map(async index => {
      const response = await fetch(new URL(`./shiota-part-${index}.bin?v=1`, import.meta.url));
      if (!response.ok) throw Error(`Shiota: ${response.status}`);
      return new Uint8Array(await response.arrayBuffer());
    }));
    const bytes = new Uint8Array(parts.reduce((sum, part) => sum + part.byteLength, 0));
    let cursor = 0;
    for (const part of parts) {
      bytes.set(part, cursor);
      cursor += part.byteLength;
    }
    return loader.parseAsync(bytes.buffer, new URL('./', import.meta.url).href);
  }

  const fail = error => {
    failed = true;
    console.warn('Shiota не загрузился', error);
  };
  if (location.hostname.endsWith('.e2b.app') || new URLSearchParams(location.search).has('previewAvatar')) {
    loadPreview().then(done).catch(() => loader.load(source.href, done, undefined, fail));
  } else {
    loader.load(new URL('./Shiota.glb?v=verified-2', import.meta.url).href, done, undefined,
      () => loadPreview().then(done).catch(fail));
  }

  // Cyclic pose keys: contact, weight acceptance, passing, toe-off and swing.
  const gait = [
    [0, -0.47, 0.20, 0.12, 0.47, 0.40], [0.12, -0.24, 0.39, -0.08, 0.27, 0.60],
    [0.28, 0.12, 0.30, -0.18, -0.14, 0.77], [0.46, 0.52, 0.43, -0.30, -0.44, 0.48],
    [0.58, 0.37, 0.96, 0.11, -0.33, 0.36], [0.73, -0.19, 1.14, 0.15, 0.02, 0.47],
    [0.89, -0.53, 0.48, 0.18, 0.42, 0.58], [1, -0.47, 0.20, 0.12, 0.47, 0.40],
  ];
  function gaitPose(time) {
    const index = gait.findIndex(row => row[0] > time);
    const a = gait[index - 1];
    const b = gait[index];
    let t = (time - a[0]) / (b[0] - a[0]);
    t = t * t * (3 - 2 * t);
    return a.slice(1).map((value, i) => T.MathUtils.lerp(value, b[i + 1], t));
  }

  const inverse = new T.Quaternion();
  const motion = new T.Vector3();
  const offset = new T.Quaternion();
  const angles = new T.Euler();
  let heading = 0;
  let phase = 0;
  let stride = 0;
  let clock = 0;
  let land = 0;
  let lastGround = false;
  let wasActive = false;
  let wasSupported = false;
  let sprintWeight = 0;
  let previousVy = 0;
  let airPeakY = null;
  let landingWeight = 0;
  function pose(name, x, y, z, dt) {
    const joint = joints.get(name);
    if (!joint) return;
    const blend = 1 - Math.exp(-20 * dt);
    joint.rot.x += (x - joint.rot.x) * blend;
    joint.rot.y += (y - joint.rot.y) * blend;
    joint.rot.z += (z - joint.rot.z) * blend;
    offset.setFromEuler(angles.set(joint.rot.x, joint.rot.y, joint.rot.z));
    joint.object.quaternion.copy(joint.rest).multiply(offset);
  }

  // Pin the ankle briefly during ground contact; release smoothly before toe-off.
  const contacts = { '.L': { last: 1 }, '.R': { last: 1 } };
  const hipPos = new T.Vector3();
  const kneePos = new T.Vector3();
  const anklePos = new T.Vector3();
  const goal = new T.Vector3();
  const axis = new T.Vector3();
  const bend = new T.Vector3();
  const kneeGoal = new T.Vector3();
  const from = new T.Vector3();
  const to = new T.Vector3();
  const rotation = new T.Quaternion();
  const parentQ = new T.Quaternion();
  function align(bone, fromDir, toDir) {
    if (fromDir.lengthSq() < 1e-8 || toDir.lengthSq() < 1e-8) return;
    rotation.setFromUnitVectors(fromDir.normalize(), toDir.normalize());
    bone.parent.getWorldQuaternion(parentQ);
    rotation.premultiply(parentQ.clone().invert()).multiply(parentQ);
    bone.quaternion.premultiply(rotation);
    bone.updateWorldMatrix(false, true);
  }
  function plantFoot(side, time, enabled, groundY, contactEnd) {
    const state = contacts[side];
    const hip = joints.get(`Thigh${side}`)?.object;
    const knee = joints.get(`Shin${side}`)?.object;
    const foot = joints.get(`Foot${side}`)?.object;
    const touching = enabled && time < contactEnd;
    if (!hip || !knee || !foot || !touching) {
      state.point = null;
      state.last = time;
      return;
    }
    hip.getWorldPosition(hipPos);
    knee.getWorldPosition(kneePos);
    foot.getWorldPosition(anklePos);
    if (!state.point) {
      state.point = anklePos.clone();
      state.point.y = groundY + 0.092;
      state.begin = time;
    }
    if (Math.abs(state.point.y - (groundY + 0.092)) > 0.19 || state.point.distanceToSquared(anklePos) > 0.36) {
      state.point = null;
      state.last = time;
      return;
    }
    const weight = T.MathUtils.smoothstep(time - state.begin, 0, 0.065)
      * (1 - T.MathUtils.smoothstep(time, contactEnd - 0.09, contactEnd));
    goal.copy(anklePos).lerp(state.point, weight * 0.9);
    const upper = hipPos.distanceTo(kneePos);
    const lower = kneePos.distanceTo(anklePos);
    axis.subVectors(goal, hipPos);
    const reach = T.MathUtils.clamp(axis.length(), Math.abs(upper - lower) + 0.012, upper + lower - 0.012);
    axis.normalize();
    bend.subVectors(kneePos, hipPos).addScaledVector(axis, -bend.dot(axis)).normalize();
    if (bend.lengthSq() < 0.1) return;
    const along = (upper * upper + reach * reach - lower * lower) / (2 * reach);
    const across = Math.sqrt(Math.max(0, upper * upper - along * along));
    kneeGoal.copy(hipPos).addScaledVector(axis, along).addScaledVector(bend, across);
    goal.copy(hipPos).addScaledVector(axis, reach);
    align(hip, from.subVectors(kneePos, hipPos), to.subVectors(kneeGoal, hipPos));
    knee.getWorldPosition(kneePos);
    foot.getWorldPosition(anklePos);
    align(knee, from.subVectors(anklePos, kneePos), to.subVectors(goal, kneePos));
    state.last = time;
  }

  return {
    get ready() { return loaded; },
    get failed() { return failed; },
    get landingLocked() { return landingSequence && !landingSequenceFinished; },
    cancelLanding() {
      airSequence = null;
      airSequenceFinished = true;
      landingSequence = false;
      landingSequenceFinished = true;
      wasActive = false;
      wasSupported = false;
      lastGround = false;
      previousVy = 0;
      airPeakY = null;
      setMotion(null, false, 0.08);
    },
    destroy() {
      disposed = true;
      pivot.visible = false;
      world.remove(pivot);
      motionMixer?.stopAllAction();
    },
    update({ active, pos, frame, wish, yaw, velocity, ground, onWall, kick, sprinting, dt }) {
      pivot.visible = active;
      if (!active) {
        wasActive = false;
        wasSupported = false;
        airSequence = null;
        airSequenceFinished = true;
        landingSequence = false;
        landingSequenceFinished = true;
        airPeakY = null;
        setMotion(null);
        contacts['.L'].point = contacts['.R'].point = null;
        return;
      }

      clock += dt;
      pivot.position.copy(pos);
      pivot.quaternion.copy(frame);
      motion.copy(velocity).applyQuaternion(inverse.copy(frame).invert());
      const speed = Math.hypot(motion.x, motion.z);
      const supported = ground || onWall;
      const moving = speed > 0.55 && supported;
      const cycleRate = T.MathUtils.clamp(speed / 4.4, 0.90, 4.125);
      const justLaunched = wasActive && wasSupported && !supported;
      const justLanded = wasActive && !wasSupported && ground;
      if (justLaunched) airPeakY = pos.y;
      if (!supported) airPeakY = Math.max(airPeakY ?? pos.y, pos.y);
      const fallHeight = justLanded ? Math.max(0, (airPeakY ?? pos.y) - pos.y) : 0;
      if (supported) airPeakY = null;
      const wanted = moving
        ? Math.atan2(-motion.x, -motion.z)
        : wish.lengthSq() > 0.05
          ? Math.atan2(-wish.x, -wish.z)
          : (wasActive ? heading : yaw);
      if (!wasActive) heading = wanted;
      else heading += Math.atan2(Math.sin(wanted - heading), Math.cos(wanted - heading)) * (1 - Math.exp(-12 * dt));
      orientation.rotation.y = heading;

      if (wasActive && ground && !lastGround) {
        land = 0.23;
        landingWeight = T.MathUtils.clamp(-previousVy / 16, 0.24, 1);
      }
      lastGround = ground;
      previousVy = velocity.y;
      wasActive = true;
      land = Math.max(0, land - dt);
      if (moving) phase = (phase + dt * cycleRate) % 1;
      stride = T.MathUtils.damp(stride, moving ? Math.min(1, speed / 5) : 0, 11, dt);
      sprintWeight = T.MathUtils.damp(sprintWeight, moving && (sprinting || onWall) ? 1 : 0, 9, dt);

      const cycle = phase * 2 * Math.PI;
      const weight = Math.sin(cycle);
      const air = !supported;
      const rising = T.MathUtils.smoothstep(velocity.y, -3, 8);
      const impact = Math.sin(Math.PI * Math.pow(land / 0.23, 2)) * landingWeight;
      const push = air ? T.MathUtils.smoothstep(kick, 0.10, 0.34) : 0;
      body.rotation.x = T.MathUtils.damp(body.rotation.x, -(.07 + .16 * sprintWeight) * stride + air * (.05 - .15 * rising), 13, dt);
      body.position.y = T.MathUtils.damp(body.position.y,
        (supported ? -.027 + (.026 + .019 * sprintWeight) * Math.cos(cycle * 2 - .75) * stride : 0) - impact * .11, 19, dt);
      body.position.x = T.MathUtils.damp(body.position.x, weight * .031 * stride, 14, dt);
      pose('Pelvis', impact * .09, -.075 * weight * stride, .062 * Math.cos(cycle) * stride, dt);
      pose('Spine', .06 * stride + impact * .18, weight * .045 * stride, -.037 * Math.cos(cycle) * stride, dt);
      pose('Chest', .018 * Math.sin(clock * 3.1), weight * .11 * stride, -weight * .035 * stride, dt);
      pose('Neck', -.09 * sprintWeight + impact * .08, -weight * .032 * stride, 0, dt);
      pose('Head', -.06 * stride + push * .12, -weight * .025 * stride, 0, dt);

      for (const [side, shift, sign] of [['.L', 0, 1], ['.R', 0.5, -1]]) {
        const [hip, knee, foot, arm, elbow] = gaitPose((phase + shift) % 1);
        const stretch = .9 + .23 * sprintWeight;
        pose(`Thigh${side}`, air ? -.10 - rising * (sign > 0 ? .73 : .38) + push * .32 : hip * stride * stretch - impact * .36, 0, sign * .045 * stride, dt);
        pose(`Shin${side}`, air ? .19 + rising * .56 - push * .14 : knee * stride + impact * .62, 0, 0, dt);
        pose(`Foot${side}`, air ? -.16 + push * .31 : foot * stride - impact * .14, 0, 0, dt);
        pose(`Clavicle${side}`, 0, 0, sign * (.04 * stride + .09 * push), dt);
        pose(`UpperArm${side}`, air ? -.18 - rising * .46 + push * .58 : arm * stride * stretch + impact * .29,
          0, sign * (-1.33 + (air ? .31 + .18 * push : .055 * stride)), dt);
        pose(`Forearm${side}`, 0, -sign * (air ? .24 + rising * .5 : .10 + elbow * stride + .50 * sprintWeight), 0, dt);
      }

      if (loaded) {
        pivot.updateMatrixWorld(true);
        for (const [side, shift] of [['.L', 0], ['.R', 0.5]]) {
          plantFoot(side, (phase + shift) % 1, ground && moving && !onWall && stride > .35, pos.y, .41 - .11 * sprintWeight);
        }
      }

      if (motionMixer) {
        if (justLaunched) {
          const launchMotion = sprinting && speed > 10.5 ? 'flip' : 'jump';
          airSequence = motionActions.has(launchMotion) ? launchMotion : null;
          airSequenceFinished = !airSequence;
          landingSequence = false;
          landingSequenceFinished = true;
        }
        if (justLanded) {
          airSequence = null;
          airSequenceFinished = true;
          landingSequence = fallHeight >= MIN_LANDING_FALL_HEIGHT && motionActions.has('landing');
          landingSequenceFinished = !landingSequence;
        }

        let wantedMotion = null;
        if (landingSequence && !landingSequenceFinished) wantedMotion = 'landing';
        else if (!supported) {
          const holdTakeoffPose = airSequence === 'flip' && airSequenceFinished && velocity.y > -0.5;
          wantedMotion = airSequence && (!airSequenceFinished || holdTakeoffPose) ? airSequence : 'falling';
        } else {
          airSequence = null;
          airSequenceFinished = true;
          if (moving) {
            wantedMotion = sprinting || onWall
              ? 'fastRun'
              : (motionActions.has('walk') ? 'walk' : null);
          }
        }
        setMotion(wantedMotion, false, justLanded ? 0.08 : 0.22);
        if (currentMotion === 'fastRun' || currentMotion === 'walk') {
          const locomotionAction = motionActions.get(currentMotion);
          locomotionAction?.setEffectiveTimeScale(cycleRate * locomotionAction.getClip().duration);
        }
        motionMixer.update(dt);
        motionBlend = T.MathUtils.damp(motionBlend, currentMotion ? 1 : 0, currentMotion ? 11 : 14, dt);
        if (motionBlend > 0.0001) {
          for (const pair of motionBones) {
            pair.real.quaternion.slerp(pair.animated.quaternion, motionBlend);
            pair.real.position.lerp(pair.animated.position, motionBlend);
          }
        }
      }

      wasSupported = supported;
    },
  };
}
