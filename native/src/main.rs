use bevy::input::mouse::MouseMotion;
use bevy::prelude::*;
use bevy::render::alpha::AlphaMode;
use bevy::render::mesh::{Indices, PrimitiveTopology};
use bevy::render::render_asset::RenderAssetUsages;
use flate2::read::GzDecoder;
use std::collections::HashMap;
use std::io::{Cursor, Read};

const CITY_SCALE: f32 = 2.0;
const WALK_SPEED: f32 = 14.7 * 1.5 * 0.75;
const WALK_START_SPEED: f32 = 7.8 * 1.5 * 0.75;
const RUN_SPEED: f32 = 21.9 * 1.5;
const RUN_START_SPEED: f32 = 10.5 * 1.5;
const BUILDUP_TIME: f32 = 2.0;
const GRAVITY: f32 = 20.0;
const JUMP_SPEED: f32 = 16.2;
const FLOOR_CELL: f32 = 10.0;

const CITY_BYTES: &[u8] = include_bytes!("../../assets/flooded-city.bin.gz");
const ROOFS_JSON: &[u8] = include_bytes!("../../assets/city-roofs.json");

fn main() {
    App::new()
        .insert_resource(ClearColor(Color::srgb(0.61, 0.76, 0.80)))
        .insert_resource(Msaa::Sample4)
        .init_resource::<PlayerState>()
        .add_plugins(DefaultPlugins.set(WindowPlugin {
            primary_window: Some(Window {
                title: "Пузырь — Rust Native (первый этап)".to_string(),
                resolution: (1366.0, 768.0).into(),
                ..default()
            }),
            ..default()
        }))
        .add_systems(Startup, setup)
        .add_systems(Update, (move_player, follow_camera))
        .run();
}

#[derive(Component)]
struct Player;

#[derive(Component)]
struct FollowCamera;

#[derive(Resource)]
struct PlayerState {
    position: Vec3,
    velocity: Vec3,
    yaw: f32,
    pitch: f32,
    buildup: f32,
    grounded: bool,
    spawn: Vec3,
}

impl Default for PlayerState {
    fn default() -> Self {
        Self {
            position: Vec3::new(2.5, 79.0, 5.0),
            velocity: Vec3::ZERO,
            yaw: 0.0,
            pitch: -0.20,
            buildup: 0.0,
            grounded: false,
            spawn: Vec3::new(2.5, 79.0, 5.0),
        }
    }
}

#[derive(Default)]
struct LayerMesh {
    positions: Vec<[f32; 3]>,
    colors: Vec<[f32; 4]>,
    indices: Vec<u32>,
}

#[derive(Clone, Copy)]
struct FloorTriangle {
    a: Vec3,
    b: Vec3,
    c: Vec3,
}

#[derive(Resource, Default)]
struct FloorGrid {
    triangles: Vec<FloorTriangle>,
    cells: HashMap<(i32, i32), Vec<usize>>,
    broad: Vec<usize>,
}

impl FloorGrid {
    fn insert(&mut self, a: Vec3, b: Vec3, c: Vec3) {
        let normal = (b - a).cross(c - a);
        let length = normal.length();
        if length < 1.0e-5 || normal.y.abs() / length < 0.42 {
            return;
        }

        let index = self.triangles.len();
        self.triangles.push(FloorTriangle { a, b, c });
        let min_x = a.x.min(b.x).min(c.x);
        let max_x = a.x.max(b.x).max(c.x);
        let min_z = a.z.min(b.z).min(c.z);
        let max_z = a.z.max(b.z).max(c.z);
        let x0 = (min_x / FLOOR_CELL).floor() as i32;
        let x1 = (max_x / FLOOR_CELL).floor() as i32;
        let z0 = (min_z / FLOOR_CELL).floor() as i32;
        let z1 = (max_z / FLOOR_CELL).floor() as i32;
        let cells_wide = (x1 - x0 + 1).max(1) as usize;
        let cells_deep = (z1 - z0 + 1).max(1) as usize;

        if cells_wide.saturating_mul(cells_deep) > 128 {
            self.broad.push(index);
            return;
        }
        for x in x0..=x1 {
            for z in z0..=z1 {
                self.cells.entry((x, z)).or_default().push(index);
            }
        }
    }

    fn height_at(&self, x: f32, z: f32, min_y: f32, max_y: f32) -> Option<f32> {
        let cell = (
            (x / FLOOR_CELL).floor() as i32,
            (z / FLOOR_CELL).floor() as i32,
        );
        let mut best = None;
        if let Some(indices) = self.cells.get(&cell) {
            for &index in indices {
                if let Some(y) = self.triangle_height(self.triangles[index], x, z, min_y, max_y) {
                    best = Some(best.map_or(y, |current: f32| current.max(y)));
                }
            }
        }
        for &index in &self.broad {
            if let Some(y) = self.triangle_height(self.triangles[index], x, z, min_y, max_y) {
                best = Some(best.map_or(y, |current: f32| current.max(y)));
            }
        }
        best
    }

    fn triangle_height(
        &self,
        triangle: FloorTriangle,
        x: f32,
        z: f32,
        min_y: f32,
        max_y: f32,
    ) -> Option<f32> {
        let a = triangle.a;
        let b = triangle.b;
        let c = triangle.c;
        let denominator = (b.z - c.z) * (a.x - c.x) + (c.x - b.x) * (a.z - c.z);
        if denominator.abs() < 1.0e-7 {
            return None;
        }
        let u = ((b.z - c.z) * (x - c.x) + (c.x - b.x) * (z - c.z)) / denominator;
        let v = ((c.z - a.z) * (x - c.x) + (a.x - c.x) * (z - c.z)) / denominator;
        let w = 1.0 - u - v;
        if u < -0.002 || v < -0.002 || w < -0.002 {
            return None;
        }
        let y = u * a.y + v * b.y + w * c.y;
        (y >= min_y && y <= max_y).then_some(y)
    }
}

#[derive(serde::Deserialize)]
struct RoofRecord {
    name: String,
    roof: [f32; 3],
}

fn setup(
    mut commands: Commands,
    mut meshes: ResMut<Assets<Mesh>>,
    mut materials: ResMut<Assets<StandardMaterial>>,
    mut player: ResMut<PlayerState>,
) {
    let (layers, floor) = match decode_city(CITY_BYTES) {
        Ok(data) => data,
        Err(error) => {
            error!("Не удалось загрузить геометрию города: {error}");
            return;
        }
    };
    commands.insert_resource(floor);

    for (layer_index, data) in layers.into_iter().enumerate() {
        if data.indices.is_empty() {
            continue;
        }
        let mut mesh = Mesh::new(
            PrimitiveTopology::TriangleList,
            RenderAssetUsages::MAIN_WORLD | RenderAssetUsages::RENDER_WORLD,
        );
        mesh.insert_attribute(Mesh::ATTRIBUTE_POSITION, data.positions);
        mesh.insert_attribute(Mesh::ATTRIBUTE_COLOR, data.colors);
        mesh.insert_indices(Indices::U32(data.indices));
        mesh.compute_normals();

        let glass = layer_index == 1;
        let material = StandardMaterial {
            base_color: if glass {
                Color::srgba(0.68, 0.84, 0.86, 0.43)
            } else {
                Color::WHITE
            },
            perceptual_roughness: if glass { 0.25 } else { 0.86 },
            alpha_mode: if glass { AlphaMode::Blend } else { AlphaMode::Opaque },
            cull_mode: None,
            ..default()
        };
        commands.spawn(PbrBundle {
            mesh: meshes.add(mesh),
            material: materials.add(material),
            ..default()
        });
    }

    if let Ok(records) = serde_json::from_slice::<Vec<RoofRecord>>(ROOFS_JSON) {
        if let Some(hotel) = records.iter().find(|roof| roof.name == "Разбитая гостиница") {
            player.spawn = Vec3::new(hotel.roof[0], hotel.roof[1], hotel.roof[2]) * CITY_SCALE
                + Vec3::Y * 1.8;
            player.position = player.spawn;
        }
        if let Some(next) = records.iter().find(|roof| roof.name == "Соседний корпус") {
            let target = Vec3::new(next.roof[0], next.roof[1], next.roof[2]) * CITY_SCALE;
            let delta = target - player.position;
            player.yaw = (-delta.x).atan2(-delta.z);
        }
    }

    commands.spawn(DirectionalLightBundle {
        directional_light: DirectionalLight {
            illuminance: 9_500.0,
            shadows_enabled: false,
            ..default()
        },
        transform: Transform::from_xyz(-73.0, 90.0, 62.3).looking_at(Vec3::ZERO, Vec3::Y),
        ..default()
    });

    let player_mesh = meshes.add(Capsule3d::default());
    let player_material = materials.add(StandardMaterial {
        base_color: Color::srgb(0.13, 0.75, 0.68),
        perceptual_roughness: 0.68,
        ..default()
    });
    commands.spawn((
        PbrBundle {
            mesh: player_mesh,
            material: player_material,
            transform: Transform::from_translation(player.position + Vec3::Y * 0.9),
            ..default()
        },
        Player,
    ));

    commands.spawn((
        Camera3dBundle {
            transform: Transform::from_xyz(0.0, 0.0, 5.0).looking_at(Vec3::ZERO, Vec3::Y),
            camera: Camera {
                hdr: true,
                ..default()
            },
            ..default()
        },
        FollowCamera,
    ));

    info!("Rust Native: город загружен. WASD — ходьба, Shift — бег, Space — прыжок, правая кнопка мыши — обзор.");
}

fn decode_city(compressed: &[u8]) -> Result<(Vec<LayerMesh>, FloorGrid), String> {
    let mut decoder = GzDecoder::new(compressed);
    let mut bytes = Vec::new();
    decoder
        .read_to_end(&mut bytes)
        .map_err(|error| format!("gzip: {error}"))?;
    let mut cursor = Cursor::new(bytes.as_slice());
    let magic = read_u32(&mut cursor)?;
    if magic != 0x4c42_5542 {
        return Err(format!("неверная сигнатура BUBL: {magic:#x}"));
    }
    let mesh_count = read_u32(&mut cursor)?;
    let mut layers = (0..5).map(|_| LayerMesh::default()).collect::<Vec<_>>();
    let mut floor = FloorGrid::default();

    for _ in 0..mesh_count {
        let mut header = [0_u8; 12];
        cursor
            .read_exact(&mut header)
            .map_err(|error| format!("заголовок mesh: {error}"))?;
        let layer_index = header[0] as usize;
        let wide_indices = header[1] != 0;
        let vertex_count = u32::from_le_bytes(header[4..8].try_into().unwrap()) as usize;
        let index_count = u32::from_le_bytes(header[8..12].try_into().unwrap()) as usize;
        if layer_index >= layers.len() {
            return Err(format!("слой {layer_index} вне диапазона"));
        }

        let mut vertices = Vec::with_capacity(vertex_count);
        for _ in 0..vertex_count {
            let mut packed = [0_u8; 6];
            cursor
                .read_exact(&mut packed)
                .map_err(|error| format!("позиция вершины: {error}"))?;
            vertices.push(Vec3::new(
                i16::from_le_bytes([packed[0], packed[1]]) as f32 * CITY_SCALE / 40.0,
                i16::from_le_bytes([packed[2], packed[3]]) as f32 * CITY_SCALE / 40.0,
                i16::from_le_bytes([packed[4], packed[5]]) as f32 * CITY_SCALE / 40.0,
            ));
        }

        let mut raw_colors = vec![0_u8; vertex_count.saturating_mul(3)];
        cursor
            .read_exact(&mut raw_colors)
            .map_err(|error| format!("цвет вершины: {error}"))?;
        let colors = raw_colors
            .chunks_exact(3)
            .map(|rgb| [rgb[0] as f32 / 255.0, rgb[1] as f32 / 255.0, rgb[2] as f32 / 255.0, 1.0])
            .collect::<Vec<_>>();

        let mut local_indices = Vec::with_capacity(index_count);
        for _ in 0..index_count {
            let index = if wide_indices {
                read_u32(&mut cursor)?
            } else {
                let mut raw = [0_u8; 2];
                cursor
                    .read_exact(&mut raw)
                    .map_err(|error| format!("индекс вершины: {error}"))?;
                u16::from_le_bytes(raw) as u32
            };
            if index as usize >= vertex_count {
                return Err(format!("индекс вершины {index} вне диапазона"));
            }
            local_indices.push(index);
        }

        if layer_index == 0 {
            for triangle in local_indices.chunks_exact(3) {
                floor.insert(
                    vertices[triangle[0] as usize],
                    vertices[triangle[1] as usize],
                    vertices[triangle[2] as usize],
                );
            }
        }

        let layer = &mut layers[layer_index];
        let base = layer.positions.len() as u32;
        layer.positions.extend(vertices.iter().map(|v| v.to_array()));
        layer.colors.extend(colors);
        layer
            .indices
            .extend(local_indices.into_iter().map(|index| index + base));
    }

    Ok((layers, floor))
}

fn read_u32(reader: &mut Cursor<&[u8]>) -> Result<u32, String> {
    let mut bytes = [0_u8; 4];
    reader
        .read_exact(&mut bytes)
        .map_err(|error| format!("u32: {error}"))?;
    Ok(u32::from_le_bytes(bytes))
}

fn move_player(
    time: Res<Time>,
    keyboard: Res<ButtonInput<KeyCode>>,
    mouse_buttons: Res<ButtonInput<MouseButton>>,
    mut mouse_motion: EventReader<MouseMotion>,
    floor: Res<FloorGrid>,
    mut state: ResMut<PlayerState>,
    mut player_query: Query<&mut Transform, With<Player>>,
) {
    let dt = time.delta_seconds().min(0.05);
    if dt <= 0.0 {
        return;
    }

    if mouse_buttons.pressed(MouseButton::Right) {
        for motion in mouse_motion.read() {
            state.yaw -= motion.delta.x * 0.0028;
            state.pitch = (state.pitch - motion.delta.y * 0.0022).clamp(-0.72, 0.45);
        }
    } else {
        for _ in mouse_motion.read() {}
    }

    let forward = Vec3::new(-state.yaw.sin(), 0.0, -state.yaw.cos());
    let right = Vec3::new(state.yaw.cos(), 0.0, -state.yaw.sin());
    let mut wish = Vec3::ZERO;
    if keyboard.pressed(KeyCode::KeyW) || keyboard.pressed(KeyCode::ArrowUp) {
        wish += forward;
    }
    if keyboard.pressed(KeyCode::KeyS) || keyboard.pressed(KeyCode::ArrowDown) {
        wish -= forward;
    }
    if keyboard.pressed(KeyCode::KeyD) || keyboard.pressed(KeyCode::ArrowRight) {
        wish += right;
    }
    if keyboard.pressed(KeyCode::KeyA) || keyboard.pressed(KeyCode::ArrowLeft) {
        wish -= right;
    }
    if wish.length_squared() > 1.0 {
        wish = wish.normalize();
    }

    if wish.length_squared() < 0.01 {
        state.buildup = (state.buildup - dt * 1.8).max(0.0);
    } else if state.grounded {
        state.buildup = (state.buildup + dt / BUILDUP_TIME).min(1.0);
    }
    let pace = state.buildup * state.buildup * (3.0 - 2.0 * state.buildup);
    let sprinting = keyboard.pressed(KeyCode::ShiftLeft) || keyboard.pressed(KeyCode::ShiftRight);
    let target_speed = if sprinting {
        RUN_START_SPEED + (RUN_SPEED - RUN_START_SPEED) * pace
    } else {
        WALK_START_SPEED + (WALK_SPEED - WALK_START_SPEED) * pace
    };

    let horizontal_target = wish * target_speed;
    let horizontal_response = if state.grounded { 16.0 } else { 3.6 };
    let blend = 1.0 - (-horizontal_response * dt).exp();
    state.velocity.x += (horizontal_target.x - state.velocity.x) * blend;
    state.velocity.z += (horizontal_target.z - state.velocity.z) * blend;

    if keyboard.just_pressed(KeyCode::Space) && state.grounded {
        state.velocity.y = JUMP_SPEED;
        state.grounded = false;
    }

    let old_y = state.position.y;
    state.velocity.y -= GRAVITY * dt;
    let displacement = state.velocity * dt;
    state.position += displacement;
    state.grounded = false;

    if state.velocity.y <= 0.0 {
        if let Some(height) = floor.height_at(
            state.position.x,
            state.position.z,
            state.position.y - 0.42,
            old_y + 0.35,
        ) {
            state.position.y = height;
            state.velocity.y = 0.0;
            state.grounded = true;
        }
    }

    if state.position.y < -50.0 {
        state.position = state.spawn;
        state.velocity = Vec3::ZERO;
        state.grounded = false;
        state.buildup = 0.0;
    }

    if let Ok(mut transform) = player_query.get_single_mut() {
        transform.translation = state.position + Vec3::Y * 0.9;
        transform.rotation = Quat::from_rotation_y(state.yaw);
    }
}

fn follow_camera(
    state: Res<PlayerState>,
    mut camera_query: Query<&mut Transform, (With<FollowCamera>, Without<Player>)>,
) {
    let Ok(mut camera) = camera_query.get_single_mut() else {
        return;
    };
    let aim = state.position + Vec3::Y * 1.0;
    let horizontal = state.yaw.cos() * state.pitch.cos();
    let vertical = state.pitch.sin();
    let depth = state.yaw.sin() * state.pitch.cos();
    let look = Vec3::new(-depth, vertical, -horizontal).normalize_or_zero();
    camera.translation = aim - look * 5.8 + Vec3::Y * 0.15;
    camera.look_at(aim, Vec3::Y);
}
