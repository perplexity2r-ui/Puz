# Puz

## Shiota animation authoring

The in-game Shiota clips are authored directly on the character's 103-bone VRoid `J_Bip` rig in `assets/Shiota-Animations.blend`; the runtime set is not retargeted from Mixamo. `tools/create_shiota_animations_blender.py` creates the Blender actions, and `tools/pack_blender_animations.mjs` compiles their animated bone channels into `assets/shiota-animations.json` for Three.js.

The five runtime roles and names stay stable:

- `fastRun` — hand-keyed cyclic sprint, used while sprinting or running on a wall.
- `jump` — running jump on a regular takeoff.
- `flip` — forward flip on a fast sprint jump.
- `falling` — looping falling pose during longer falls.
- `landing` — hard landing after a forceful impact.

The existing procedural gait still handles ordinary movement and remains the fallback if the clip pack cannot be loaded. The gameplay runtime crossfades the authored clips into those movement states.

To regenerate the Blender source and runtime pack, install Node dependencies and have Blender available on `PATH`, then run:

```sh
npm install
npm run author:shiota
```

The authoring command saves the editable `.blend` and uses a temporary GLB in `/tmp` to build the runtime JSON. The old Mixamo retargeter is retained only for comparison: `npm run retarget:shiota` writes a separate `assets/shiota-animations-mixamo.json` and does not replace the authored runtime pack.
