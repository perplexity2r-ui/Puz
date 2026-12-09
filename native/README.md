# Puzir Native (Rust) — Windows test build

This is the first native Rust port milestone. It opens a real Bevy/wgpu desktop window; it does not launch a browser or embed a WebView. The flooded-city mesh and roof spawn data are compiled into the executable.

## Build

```powershell
cargo build --manifest-path native/Cargo.toml --release
```

The GitHub Actions workflow builds `x86_64-pc-windows-msvc` and uploads `Puzir-Rust-Windows-x64.zip` as the `Puzir-Rust-Windows-x64` workflow artifact.

## Current test milestone

- Loads the original compressed city mesh, vertex colors, and roof spawn data.
- Opens a native 3D window and draws the city using Bevy/wgpu.
- WASD/arrow keys move, Shift runs, Space jumps, and holding the right mouse button rotates the third-person camera.
- Ordinary walking keeps the existing 25% speed reduction, the 1.5× baseline and two-second buildup; run/sprint speeds retain their existing values.

## Not yet at 1:1 parity

This is a staged port, not the completed rewrite. The current Rust milestone does not yet include Shiota's animated rig and authored clips, wall-running, bubble bounce/placement, breakable glass, the map editor, water/reflections, or Radmin multiplayer. These must be ported and verified in later stages before calling the Rust version feature-complete.
