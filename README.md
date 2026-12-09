# Puz

## Shiota animation authoring and integration

The game keeps Shiota's original 103-bone VRoid `J_Bip` rig and skin weights. The four newer, user-authored FBX actions in `примеры анимации/` use a Mixamo-compatible source rig; `tools/retarget_shiota_animations.mjs` transfers each source bone's world-space pose change from its bind pose onto Shiota's bind pose. This avoids applying Mixamo's different local bone axes directly to the VRoid rig. For `Hard Landing`, the aerial lead-in is trimmed at the lowest-pelvis contact pose and its vertical hip travel is preserved, so recovery starts at ground contact. Player controls and movement are locked until that recovery finishes (pause and reset remain available). The existing Blender-authored forward flip is retained until a replacement is provided.

The five runtime roles remain stable:

- `fastRun` — `Fast Run1.fbx`; looped while sprinting or running on a wall.
- `falling` — the central 25–75% of `Running Jump1.fbx`, closed into a seamless loop; it starts at the midpoint pose and repeats while airborne.
- `landing` — `Hard Landing1.fbx`; one-shot after a forceful impact.
- `jump` — `Running Jump1.fbx`; the first half plays on a regular takeoff, then transitions at the midpoint to the looping `falling` section if the player remains airborne.
- `flip` — retained from the Blender-authored Shiota clip pack; one-shot for a fast sprint jump.

The procedural gait still handles ordinary movement and remains the fallback if the clip pack cannot be loaded.

To rebuild the runtime pack from the four FBX actions, install Node dependencies and run:

```sh
npm install
npm run retarget:shiota:runtime
```

`npm run author:shiota` regenerates the editable Blender project and writes its separate runtime-style pack to `assets/shiota-animations-blender.json`; it does not replace the current FBX-based runtime pack. `npm run retarget:shiota` writes an alternate comparison pack to `assets/shiota-animations-mixamo.json`.
