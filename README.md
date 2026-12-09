# Puz

## Shiota animation authoring and integration

The game keeps Shiota's original 103-bone VRoid `J_Bip` rig and skin weights. The user-authored FBX actions in `примеры анимации/` use a Mixamo-compatible source rig; `tools/retarget_shiota_animations.mjs` transfers each source bone's world-space pose change from its bind pose onto Shiota's bind pose. This avoids applying Mixamo's different local bone axes directly to the VRoid rig. For `Hard Landing`, the aerial lead-in is trimmed at the lowest-pelvis contact pose and its vertical hip travel is preserved, so recovery starts at ground contact. Player controls and movement are locked until that recovery finishes (pause and reset remain available). The existing Blender-authored forward flip is retained until a replacement is provided.

The six runtime roles are:

- `walk` — `Walking1.fbx`; looped during ordinary movement.
- `fastRun` — `Fast Run1.fbx`; looped while sprinting or running on a wall.
- `falling` — restored from `Falling Idle1.fbx`; looped during longer falls.
- `landing` — `Hard Landing1.fbx`; one-shot recovery only after a fall of 10 m or more.
- `jump` — `Running Jump1.fbx`; the first half plays on a regular takeoff, then transitions to `falling` if the player remains airborne.
- `flip` — retained from the Blender-authored Shiota clip pack; one-shot for a fast sprint jump.

Runtime animation playback is scaled to 56.25% of the authored speed (a further 25% slowdown from the previous 75% setting). Ordinary walking speed is reduced by 25% from the prior 1.5× baseline; run/sprint speeds and the two-second buildup remain unchanged. The procedural gait remains the fallback if the animation pack is unavailable.

To rebuild the runtime pack from the five FBX actions, install Node dependencies and run:

```sh
npm install
npm run retarget:shiota:runtime
```

`npm run author:shiota` regenerates the editable Blender project and writes its separate runtime-style pack to `assets/shiota-animations-blender.json`; it does not replace the current FBX-based runtime pack. `npm run retarget:shiota` writes an alternate comparison pack to `assets/shiota-animations-mixamo.json`.
