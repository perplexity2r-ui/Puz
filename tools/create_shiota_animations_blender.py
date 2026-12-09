"""Author the Shiota motion set in Blender and export the rig plus actions.

Run in Blender 4.5+ with:
  blender --background --python tools/create_shiota_animations_blender.py -- \
    --blend assets/Shiota-Animations.blend --glb /tmp/shiota-animation-source.glb

The exported GLB is an intermediate for tools/pack_blender_animations.mjs.
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector, Matrix

FPS = 30
TAU = math.tau
ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "assets" / "Shiota.glb"
DEFAULT_BLEND = ROOT / "assets" / "Shiota-Animations.blend"
DEFAULT_GLB = ROOT / "assets" / ".shiota-animation-source.glb"

SIDES = (("L", 1.0), ("R", -1.0))
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
BODY_BONES = (
    "J_Bip_C_Hips", "J_Bip_C_Spine", "J_Bip_C_Chest", "J_Bip_C_UpperChest",
    "J_Bip_C_Neck", "J_Bip_C_Head",
)


def smoothstep(value: float) -> float:
    value = max(0.0, min(1.0, value))
    return value * value * (3.0 - 2.0 * value)


def mix(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def interpolate_poses(keys, t: float):
    """Cubic-eased interpolation between hand-keyed Blender poses."""
    if t <= keys[0][0]:
        return keys[0][1], keys[0][2]
    if t >= keys[-1][0]:
        return keys[-1][1], keys[-1][2]
    for index in range(1, len(keys)):
        if t <= keys[index][0]:
            t0, rot0, loc0 = keys[index - 1]
            t1, rot1, loc1 = keys[index]
            weight = smoothstep((t - t0) / (t1 - t0))
            rotations = {}
            for name in rot0.keys() | rot1.keys():
                a = rot0.get(name, (0.0, 0.0, 0.0))
                b = rot1.get(name, (0.0, 0.0, 0.0))
                rotations[name] = tuple(mix(a[i], b[i], weight) for i in range(3))
            locations = {}
            for name in loc0.keys() | loc1.keys():
                a = loc0.get(name, (0.0, 0.0, 0.0))
                b = loc1.get(name, (0.0, 0.0, 0.0))
                locations[name] = tuple(mix(a[i], b[i], weight) for i in range(3))
            return rotations, locations
    return keys[-1][1], keys[-1][2]


def add_hand_pose(rotations, curl: float):
    for side, _ in SIDES:
        for finger in FINGERS:
            for joint in range(1, 4):
                rotations[f"J_Bip_{side}_{finger}{joint}"] = (curl, 0.0, 0.0)


def run_pose(t: float):
    phase = (t + 0.08) % 1.0
    angle = TAU * phase
    rotations = {
        "J_Bip_C_Hips": (-0.12, 0.055 * math.sin(angle), 0.025 * math.sin(angle)),
        "J_Bip_C_Spine": (0.08, -0.035 * math.sin(angle), -0.025 * math.cos(angle)),
        "J_Bip_C_Chest": (0.015 * math.sin(2.0 * angle), 0.07 * math.sin(angle), 0.025 * math.cos(angle)),
        "J_Bip_C_UpperChest": (0.02, 0.035 * math.sin(angle), 0.0),
        "J_Bip_C_Neck": (0.035, -0.025 * math.sin(angle), 0.0),
        "J_Bip_C_Head": (0.015, -0.02 * math.sin(angle), 0.0),
    }
    locations = {"J_Bip_C_Hips": (0.0, 0.0, 0.022 * (1.0 + math.cos(2.0 * angle)))}
    for side, sign in SIDES:
        offset = 0.0 if side == "L" else math.pi
        leg_phase = angle + offset
        knee_lift = max(0.0, math.sin(leg_phase + 0.4)) ** 1.5
        swing = math.sin(leg_phase)
        arm_swing = -0.50 * swing
        rotations[f"J_Bip_{side}_Shoulder"] = (0.0, 0.0, sign * 0.045)
        rotations[f"J_Bip_{side}_UpperArm"] = (arm_swing, 0.045 * math.cos(leg_phase), -sign * 1.18)
        rotations[f"J_Bip_{side}_LowerArm"] = (0.0, -sign * (0.66 + 0.08 * math.cos(leg_phase)), 0.0)
        rotations[f"J_Bip_{side}_Hand"] = (0.04 * math.sin(leg_phase), 0.0, 0.0)
        rotations[f"J_Bip_{side}_UpperLeg"] = (0.12 + 0.60 * swing, 0.0, sign * 0.035)
        rotations[f"J_Bip_{side}_LowerLeg"] = (0.16 + 0.92 * knee_lift, 0.0, 0.0)
        rotations[f"J_Bip_{side}_Foot"] = (-0.16 - 0.24 * knee_lift, 0.0, 0.0)
        rotations[f"J_Bip_{side}_ToeBase"] = (0.035 * math.sin(leg_phase), 0.0, 0.0)
    add_hand_pose(rotations, 0.045)
    return rotations, locations


FALL_KEYS = [
    (0.00, {
        "J_Bip_C_Hips": (-0.28, -0.02, 0.00), "J_Bip_C_Spine": (-0.16, 0.035, 0.015),
        "J_Bip_C_Chest": (-0.07, 0.02, 0.00), "J_Bip_C_UpperChest": (-0.02, 0.00, 0.00),
        "J_Bip_C_Neck": (0.10, 0.00, 0.00), "J_Bip_C_Head": (-0.07, 0.00, 0.00),
        "J_Bip_L_UpperArm": (0.26, 0.02, -0.68), "J_Bip_R_UpperArm": (-0.20, -0.02, 0.74),
        "J_Bip_L_LowerArm": (0.0, -0.66, 0.0), "J_Bip_R_LowerArm": (0.0, 0.78, 0.0),
        "J_Bip_L_UpperLeg": (-0.54, 0.00, 0.05), "J_Bip_R_UpperLeg": (-0.42, 0.00, -0.06),
        "J_Bip_L_LowerLeg": (0.98, 0.00, 0.0), "J_Bip_R_LowerLeg": (0.76, 0.00, 0.0),
        "J_Bip_L_Foot": (-0.22, 0.00, 0.0), "J_Bip_R_Foot": (-0.15, 0.00, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.022)}),
    (0.25, {
        "J_Bip_C_Hips": (-0.36, 0.05, -0.03), "J_Bip_C_Spine": (-0.12, -0.05, -0.02),
        "J_Bip_C_Chest": (-0.01, -0.045, 0.02), "J_Bip_C_UpperChest": (0.025, -0.02, 0.0),
        "J_Bip_C_Neck": (0.12, 0.015, 0.0), "J_Bip_C_Head": (-0.08, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.16, 0.08, -0.54), "J_Bip_R_UpperArm": (0.22, -0.08, 0.86),
        "J_Bip_L_LowerArm": (0.0, -0.84, 0.0), "J_Bip_R_LowerArm": (0.0, 0.66, 0.0),
        "J_Bip_L_UpperLeg": (-0.68, -0.02, 0.03), "J_Bip_R_UpperLeg": (-0.46, 0.02, -0.04),
        "J_Bip_L_LowerLeg": (1.02, 0.00, 0.0), "J_Bip_R_LowerLeg": (0.84, 0.00, 0.0),
        "J_Bip_L_Foot": (-0.20, 0.00, 0.0), "J_Bip_R_Foot": (-0.16, 0.00, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.040)}),
    (0.50, {
        "J_Bip_C_Hips": (-0.23, 0.02, 0.03), "J_Bip_C_Spine": (-0.05, -0.055, 0.03),
        "J_Bip_C_Chest": (0.05, -0.03, -0.02), "J_Bip_C_UpperChest": (0.035, 0.02, 0.0),
        "J_Bip_C_Neck": (0.04, 0.015, 0.0), "J_Bip_C_Head": (-0.04, 0.01, 0.0),
        "J_Bip_L_UpperArm": (-0.28, -0.04, -0.82), "J_Bip_R_UpperArm": (0.14, 0.03, 0.62),
        "J_Bip_L_LowerArm": (0.0, -0.52, 0.0), "J_Bip_R_LowerArm": (0.0, 0.82, 0.0),
        "J_Bip_L_UpperLeg": (-0.38, 0.02, 0.02), "J_Bip_R_UpperLeg": (-0.60, -0.02, -0.02),
        "J_Bip_L_LowerLeg": (0.68, 0.00, 0.0), "J_Bip_R_LowerLeg": (0.94, 0.00, 0.0),
        "J_Bip_L_Foot": (-0.14, 0.00, 0.0), "J_Bip_R_Foot": (-0.24, 0.00, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.020)}),
    (0.75, {
        "J_Bip_C_Hips": (-0.35, -0.05, 0.025), "J_Bip_C_Spine": (-0.11, 0.06, 0.0),
        "J_Bip_C_Chest": (-0.03, 0.045, -0.02), "J_Bip_C_UpperChest": (0.01, 0.0, 0.0),
        "J_Bip_C_Neck": (0.11, -0.01, 0.0), "J_Bip_C_Head": (-0.06, -0.01, 0.0),
        "J_Bip_L_UpperArm": (0.18, -0.05, -0.88), "J_Bip_R_UpperArm": (-0.14, 0.08, 0.56),
        "J_Bip_L_LowerArm": (0.0, -0.72, 0.0), "J_Bip_R_LowerArm": (0.0, 0.72, 0.0),
        "J_Bip_L_UpperLeg": (-0.63, 0.015, 0.04), "J_Bip_R_UpperLeg": (-0.44, -0.015, -0.04),
        "J_Bip_L_LowerLeg": (0.96, 0.00, 0.0), "J_Bip_R_LowerLeg": (0.80, 0.00, 0.0),
        "J_Bip_L_Foot": (-0.21, 0.00, 0.0), "J_Bip_R_Foot": (-0.16, 0.00, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.035)}),
    (1.00, {
        "J_Bip_C_Hips": (-0.28, -0.02, 0.00), "J_Bip_C_Spine": (-0.16, 0.035, 0.015),
        "J_Bip_C_Chest": (-0.07, 0.02, 0.00), "J_Bip_C_UpperChest": (-0.02, 0.00, 0.00),
        "J_Bip_C_Neck": (0.10, 0.00, 0.00), "J_Bip_C_Head": (-0.07, 0.00, 0.00),
        "J_Bip_L_UpperArm": (0.26, 0.02, -0.68), "J_Bip_R_UpperArm": (-0.20, -0.02, 0.74),
        "J_Bip_L_LowerArm": (0.0, -0.66, 0.0), "J_Bip_R_LowerArm": (0.0, 0.78, 0.0),
        "J_Bip_L_UpperLeg": (-0.54, 0.00, 0.05), "J_Bip_R_UpperLeg": (-0.42, 0.00, -0.06),
        "J_Bip_L_LowerLeg": (0.98, 0.00, 0.0), "J_Bip_R_LowerLeg": (0.76, 0.00, 0.0),
        "J_Bip_L_Foot": (-0.22, 0.00, 0.0), "J_Bip_R_Foot": (-0.15, 0.00, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.022)}),
]

JUMP_KEYS = [
    (0.00, {
        "J_Bip_C_Hips": (0.10, 0.0, 0.0), "J_Bip_C_Spine": (-0.06, 0.0, 0.0),
        "J_Bip_C_Chest": (-0.04, 0.0, 0.0), "J_Bip_C_Neck": (-0.02, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.36, 0.0, -1.10), "J_Bip_R_UpperArm": (0.36, 0.0, 1.10),
        "J_Bip_L_LowerArm": (0.0, -0.70, 0.0), "J_Bip_R_LowerArm": (0.0, 0.70, 0.0),
        "J_Bip_L_UpperLeg": (-0.54, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.66, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.72, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.85, 0.0, 0.0),
        "J_Bip_L_Foot": (-0.18, 0.0, 0.0), "J_Bip_R_Foot": (-0.20, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.01)}),
    (0.16, {
        "J_Bip_C_Hips": (0.24, 0.0, 0.0), "J_Bip_C_Spine": (-0.18, 0.0, 0.0),
        "J_Bip_C_Chest": (-0.12, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.55, 0.0, -0.96), "J_Bip_R_UpperArm": (0.55, 0.0, 0.96),
        "J_Bip_L_LowerArm": (0.0, -0.86, 0.0), "J_Bip_R_LowerArm": (0.0, 0.86, 0.0),
        "J_Bip_L_UpperLeg": (-0.72, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.80, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.92, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.98, 0.0, 0.0),
        "J_Bip_L_Foot": (-0.22, 0.0, 0.0), "J_Bip_R_Foot": (-0.22, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.04)}),
    (0.34, {
        "J_Bip_C_Hips": (-0.10, 0.0, 0.0), "J_Bip_C_Spine": (0.10, 0.0, 0.0),
        "J_Bip_C_Chest": (0.06, 0.0, 0.0), "J_Bip_C_Neck": (0.03, 0.0, 0.0),
        "J_Bip_L_UpperArm": (0.30, 0.0, -2.12), "J_Bip_R_UpperArm": (-0.30, 0.0, 2.12),
        "J_Bip_L_LowerArm": (0.0, -0.52, 0.0), "J_Bip_R_LowerArm": (0.0, 0.52, 0.0),
        "J_Bip_L_UpperLeg": (-0.36, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.30, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.36, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.42, 0.0, 0.0),
        "J_Bip_L_Foot": (0.12, 0.0, 0.0), "J_Bip_R_Foot": (0.10, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.03)}),
    (0.66, {
        "J_Bip_C_Hips": (-0.10, 0.0, 0.0), "J_Bip_C_Spine": (0.08, 0.0, 0.0),
        "J_Bip_C_Chest": (0.05, 0.0, 0.0), "J_Bip_C_Neck": (0.02, 0.0, 0.0),
        "J_Bip_L_UpperArm": (0.20, 0.0, -2.0), "J_Bip_R_UpperArm": (-0.20, 0.0, 2.0),
        "J_Bip_L_LowerArm": (0.0, -0.58, 0.0), "J_Bip_R_LowerArm": (0.0, 0.58, 0.0),
        "J_Bip_L_UpperLeg": (-0.38, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.34, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.42, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.46, 0.0, 0.0),
        "J_Bip_L_Foot": (0.04, 0.0, 0.0), "J_Bip_R_Foot": (0.02, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.015)}),
    (1.00, {
        "J_Bip_C_Hips": (-0.10, 0.0, 0.0), "J_Bip_C_Spine": (0.08, 0.0, 0.0),
        "J_Bip_C_Chest": (0.05, 0.0, 0.0), "J_Bip_C_Neck": (0.02, 0.0, 0.0),
        "J_Bip_L_UpperArm": (0.20, 0.0, -2.0), "J_Bip_R_UpperArm": (-0.20, 0.0, 2.0),
        "J_Bip_L_LowerArm": (0.0, -0.58, 0.0), "J_Bip_R_LowerArm": (0.0, 0.58, 0.0),
        "J_Bip_L_UpperLeg": (-0.38, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.34, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.42, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.46, 0.0, 0.0),
        "J_Bip_L_Foot": (0.04, 0.0, 0.0), "J_Bip_R_Foot": (0.02, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.015)}),
]

LANDING_KEYS = [
    (0.00, {
        "J_Bip_C_Hips": (0.06, 0.0, 0.0), "J_Bip_C_Spine": (-0.05, 0.0, 0.0),
        "J_Bip_C_Chest": (-0.03, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.28, 0.0, -0.92), "J_Bip_R_UpperArm": (0.28, 0.0, 0.92),
        "J_Bip_L_LowerArm": (0.0, -0.50, 0.0), "J_Bip_R_LowerArm": (0.0, 0.50, 0.0),
        "J_Bip_L_UpperLeg": (-0.36, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.30, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.52, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.48, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.01)}),
    (0.13, {
        "J_Bip_C_Hips": (0.40, 0.0, 0.0), "J_Bip_C_Spine": (-0.26, 0.0, 0.0),
        "J_Bip_C_Chest": (-0.12, 0.0, 0.0), "J_Bip_C_Neck": (0.04, 0.0, 0.0),
        "J_Bip_C_Head": (-0.04, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.52, 0.0, -0.70), "J_Bip_R_UpperArm": (0.52, 0.0, 0.70),
        "J_Bip_L_LowerArm": (0.0, -0.96, 0.0), "J_Bip_R_LowerArm": (0.0, 0.96, 0.0),
        "J_Bip_L_UpperLeg": (-0.58, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.54, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (1.18, 0.0, 0.0), "J_Bip_R_LowerLeg": (1.12, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, -0.045)}),
    (0.36, {
        "J_Bip_C_Hips": (0.32, 0.0, 0.0), "J_Bip_C_Spine": (-0.21, 0.0, 0.0),
        "J_Bip_C_Chest": (-0.10, 0.0, 0.0), "J_Bip_C_Neck": (0.04, 0.0, 0.0),
        "J_Bip_C_Head": (-0.04, 0.0, 0.0),
        "J_Bip_L_UpperArm": (-0.24, 0.0, -0.90), "J_Bip_R_UpperArm": (0.24, 0.0, 0.90),
        "J_Bip_L_LowerArm": (0.0, -0.84, 0.0), "J_Bip_R_LowerArm": (0.0, 0.84, 0.0),
        "J_Bip_L_UpperLeg": (-0.46, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.40, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.92, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.90, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, -0.02)}),
    (0.70, {
        "J_Bip_C_Hips": (-0.04, 0.0, 0.0), "J_Bip_C_Spine": (0.03, 0.0, 0.0),
        "J_Bip_C_Chest": (0.01, 0.0, 0.0), "J_Bip_C_Neck": (0.0, 0.0, 0.0),
        "J_Bip_C_Head": (0.0, 0.0, 0.0),
        "J_Bip_L_UpperArm": (0.02, 0.0, -1.16), "J_Bip_R_UpperArm": (-0.02, 0.0, 1.16),
        "J_Bip_L_LowerArm": (0.0, -0.30, 0.0), "J_Bip_R_LowerArm": (0.0, 0.30, 0.0),
        "J_Bip_L_UpperLeg": (-0.12, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.12, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.20, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.20, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.005)}),
    (1.00, {
        "J_Bip_C_Hips": (-0.04, 0.0, 0.0), "J_Bip_C_Spine": (0.03, 0.0, 0.0),
        "J_Bip_C_Chest": (0.01, 0.0, 0.0), "J_Bip_C_Neck": (0.0, 0.0, 0.0),
        "J_Bip_C_Head": (0.0, 0.0, 0.0),
        "J_Bip_L_UpperArm": (0.02, 0.0, -1.16), "J_Bip_R_UpperArm": (-0.02, 0.0, 1.16),
        "J_Bip_L_LowerArm": (0.0, -0.30, 0.0), "J_Bip_R_LowerArm": (0.0, 0.30, 0.0),
        "J_Bip_L_UpperLeg": (-0.12, 0.0, 0.02), "J_Bip_R_UpperLeg": (-0.12, 0.0, -0.02),
        "J_Bip_L_LowerLeg": (0.20, 0.0, 0.0), "J_Bip_R_LowerLeg": (0.20, 0.0, 0.0),
    }, {"J_Bip_C_Hips": (0.0, 0.0, 0.005)}),
]


def jump_pose(t: float):
    rotations, locations = interpolate_poses(JUMP_KEYS, t)
    add_hand_pose(rotations, mix(0.10, 0.02, t))
    return rotations, locations


def landing_pose(t: float):
    rotations, locations = interpolate_poses(LANDING_KEYS, t)
    add_hand_pose(rotations, 0.14 * (1.0 - smoothstep(t)))
    return rotations, locations


def falling_pose(t: float):
    rotations, locations = interpolate_poses(FALL_KEYS, t)
    wobble = math.sin(TAU * t)
    for name, value in list(rotations.items()):
        if name == "J_Bip_C_Hips":
            rotations[name] = (value[0] + 0.035 * wobble, value[1], value[2] + 0.018 * math.cos(TAU * t))
        elif name == "J_Bip_C_Chest":
            rotations[name] = (value[0], value[1] + 0.035 * wobble, value[2])
    add_hand_pose(rotations, 0.18)
    return rotations, locations


def flip_pose(t: float):
    angle = TAU * t
    rotations = {
        "J_Bip_C_Hips": (angle, 0.045 * math.sin(TAU * t), 0.0),
        "J_Bip_C_Spine": (0.12 * math.sin(TAU * t), 0.035 * math.sin(TAU * t), 0.0),
        "J_Bip_C_Chest": (0.08 * math.sin(TAU * t + 0.25), 0.025 * math.sin(TAU * t), 0.0),
        "J_Bip_C_Neck": (-0.07 * math.sin(TAU * t), 0.0, 0.0),
        "J_Bip_C_Head": (-0.10 * math.sin(TAU * t), 0.0, 0.0),
    }
    tuck = smoothstep(min(1.0, t / 0.22)) * (1.0 - smoothstep(max(0.0, (t - 0.68) / 0.25)))
    for side, sign in SIDES:
        rotations[f"J_Bip_{side}_Shoulder"] = (0.0, 0.0, sign * 0.12)
        rotations[f"J_Bip_{side}_UpperArm"] = (0.34 * math.sin(TAU * t), 0.0, sign * (1.45 - 0.72 * tuck))
        rotations[f"J_Bip_{side}_LowerArm"] = (0.0, sign * (0.55 + 0.64 * tuck), 0.0)
        rotations[f"J_Bip_{side}_Hand"] = (0.0, 0.0, 0.0)
        rotations[f"J_Bip_{side}_UpperLeg"] = (-0.20 + 0.18 * math.sin(TAU * t), 0.0, sign * 0.035)
        rotations[f"J_Bip_{side}_LowerLeg"] = (0.26 + 0.96 * tuck, 0.0, 0.0)
        rotations[f"J_Bip_{side}_Foot"] = (-0.10 - 0.28 * tuck, 0.0, 0.0)
        rotations[f"J_Bip_{side}_ToeBase"] = (0.0, 0.0, 0.0)
    locations = {"J_Bip_C_Hips": (0.0, 0.0, 0.025 * math.sin(math.pi * t))}
    add_hand_pose(rotations, 0.13 * tuck)
    return rotations, locations


def create_action(armature, name, frame_count, pose_function):
    for bone in armature.pose.bones:
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (0.0, 0.0, 0.0)
        bone.location = (0.0, 0.0, 0.0)
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    action["Authoring"] = "Hand-keyed for Shiota in Blender"
    action["FPS"] = FPS
    armature.animation_data_create()
    armature.animation_data.action = action

    rotation_bones = set()
    location_bones = set()
    for frame in range(frame_count + 1):
        t = frame / frame_count
        rotations, locations = pose_function(t)
        rotation_bones.update(rotations)
        location_bones.update(locations)
        bpy.context.scene.frame_set(frame)
        for bone_name, value in rotations.items():
            bone = armature.pose.bones.get(bone_name)
            if bone is None:
                continue
            bone.rotation_mode = "XYZ"
            bone.rotation_euler = value
            bone.keyframe_insert(data_path="rotation_euler", frame=frame, group=bone_name)
        for bone_name, value in locations.items():
            bone = armature.pose.bones.get(bone_name)
            if bone is None:
                continue
            bone.location = value
            bone.keyframe_insert(data_path="location", frame=frame, group=bone_name)

    for curve in action.fcurves:
        for key in curve.keyframe_points:
            key.interpolation = "LINEAR"
    armature.animation_data.action = None
    print(f"Blender action {name}: {frame_count / FPS:.3f}s, {len(action.fcurves)} curves, {len(rotation_bones)} bones")
    return action


def add_camera_and_lights(scene, center, radius):
    cam_data = bpy.data.cameras.new("Animation Review Camera")
    camera = bpy.data.objects.new("Animation Review Camera", cam_data)
    scene.collection.objects.link(camera)
    direction = Vector((0.20, -1.0, 0.14)).normalized()
    camera.location = center - direction * (radius * 3.5)
    look = (center - camera.location).normalized()
    world_up = Vector((0.0, 0.0, 1.0))
    right = look.cross(world_up).normalized()
    up = right.cross(look).normalized()
    camera.rotation_euler = Matrix((right, up, -look)).transposed().to_quaternion().to_euler()
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = radius * 2.65
    scene.camera = camera
    for name, offset, energy, size in (
        ("Key Light", Vector((-3.2, -4.5, 4.0)), 680.0, 3.5),
        ("Fill Light", Vector((3.5, -2.0, 1.6)), 340.0, 4.0),
        ("Rim Light", Vector((0.0, 3.0, 3.0)), 540.0, 2.5),
    ):
        data = bpy.data.lights.new(name, "AREA")
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = center + offset
        direction = center - light.location
        light.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
        data.energy = energy
        data.shape = "DISK"
        data.size = size


def cli_args():
    values = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, default=MODEL)
    parser.add_argument("--blend", type=Path, default=DEFAULT_BLEND)
    parser.add_argument("--glb", type=Path, default=DEFAULT_GLB)
    return parser.parse_args(values)


def main():
    args = cli_args()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.model.resolve()))
    armature = next((obj for obj in bpy.context.scene.objects if obj.type == "ARMATURE"), None)
    if armature is None:
        raise RuntimeError("The Shiota GLB did not import an armature")
    missing = [name for name in BODY_BONES if armature.data.bones.get(name) is None]
    if missing:
        raise RuntimeError(f"Shiota rig is missing expected bones: {missing}")

    scene = bpy.context.scene
    scene.render.fps = FPS
    scene.render.fps_base = 1.0
    scene.frame_start = 0
    scene.frame_end = 30
    for bone in armature.pose.bones:
        bone.rotation_mode = "XYZ"
        bone.rotation_euler = (0.0, 0.0, 0.0)
        bone.location = (0.0, 0.0, 0.0)

    actions = [
        create_action(armature, "Fast Run", 15, run_pose),
        create_action(armature, "Falling Idle", 24, falling_pose),
        create_action(armature, "Running Jump", 27, jump_pose),
        create_action(armature, "Running Forward Flip", 30, flip_pose),
        create_action(armature, "Hard Landing", 27, landing_pose),
    ]
    armature.animation_data.action = actions[0]
    scene.frame_start = 0
    scene.frame_end = 30

    depsgraph = bpy.context.evaluated_depsgraph_get()
    points = []
    for obj in scene.objects:
        if obj.type == "MESH":
            points.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    if points:
        lo = Vector(tuple(min(point[i] for point in points) for i in range(3)))
        hi = Vector(tuple(max(point[i] for point in points) for i in range(3)))
        center = (lo + hi) * 0.5
        radius = max(hi.z - lo.z, hi.x - lo.x, hi.y - lo.y, 1.0)
        add_camera_and_lights(scene, center, radius)

    args.blend.parent.mkdir(parents=True, exist_ok=True)
    args.glb.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(args.blend.resolve()))
    bpy.ops.export_scene.gltf(
        filepath=str(args.glb.resolve()),
        export_format="GLB",
        export_animations=True,
        export_animation_mode="ACTIONS",
        export_force_sampling=True,
        export_frame_range=True,
        export_optimize_animation_size=True,
        export_cameras=False,
        export_lights=False,
    )
    print(f"Saved Blender source: {args.blend}")
    print(f"Exported action intermediate: {args.glb}")


if __name__ == "__main__":
    main()
