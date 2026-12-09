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

## Multiplayer over Radmin VPN

The game includes a small Python HTTP/WebSocket relay for up to eight players. It relays player positions and movement/animation state; each browser still simulates its own physics and progress. The relay is intended only for a private, trusted Radmin VPN—do not expose its port to the public internet.

1. All players join the same Radmin VPN network.
2. The host runs `Start-Windows.bat` (or `python3 start.py`). Python 3 must be installed; Node.js is not required. The server listens on port 8000 on the network interfaces.
3. The host shares their Radmin VPN IPv4 address. Other players open `http://<Radmin-VPN-IP>:8000` in a browser; they should see the multiplayer status turn online.
4. If Windows Firewall asks, allow Python on the Radmin VPN network.

Players must open the host's URL, not their own local copy, so everyone connects to the same relay and loads the same game assets. If the multiplayer indicator stays offline, check that the host's server is running and all players are in the same Radmin VPN network.

## Native Rust port (in progress)

The `native/` directory contains the first Bevy/wgpu desktop milestone, built as a Windows x64 executable by `.github/workflows/native-windows.yml`. The initial build renders the existing city mesh in a native window and implements basic movement/jump. It is not yet at 1:1 feature parity: character animation, wall-running, bubbles, breakable glass, map editor, water/reflections, and Radmin multiplayer still need porting. The GitHub Actions artifact is intended for testing this milestone, not as a finished replacement for the browser build.

To rebuild the runtime pack from the five FBX actions, install Node dependencies and run:

```sh
npm install
npm run retarget:shiota:runtime
```

`npm run author:shiota` regenerates the editable Blender project and writes its separate runtime-style pack to `assets/shiota-animations-blender.json`; it does not replace the current FBX-based runtime pack. `npm run retarget:shiota` writes an alternate comparison pack to `assets/shiota-animations-mixamo.json`.
