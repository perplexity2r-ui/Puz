import * as T from '../three.js';

const ENDPOINT = '/multiplayer';
const SEND_INTERVAL_MS = 50;
const RECONNECT_DELAY_MS = 2500;
const MAX_REMOTE_SPEED = 100;

function cloneState(state) {
  return {
    active: state.active,
    pos: state.pos.clone(),
    frame: state.frame.clone(),
    wish: state.wish.clone(),
    yaw: state.yaw,
    velocity: state.velocity.clone(),
    ground: state.ground,
    onWall: state.onWall,
    kick: state.kick,
    sprinting: state.sprinting,
    dt: state.dt,
  };
}

function readVector(values, size, limit = 10000) {
  if (!Array.isArray(values) || values.length !== size
    || values.some(value => !Number.isFinite(value) || Math.abs(value) > limit)) return null;
  return values;
}

function parseState(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const pos = readVector(raw.pos, 3);
  const frame = readVector(raw.frame, 4, 2);
  const wish = readVector(raw.wish, 3, 2);
  const velocity = readVector(raw.velocity, 3, MAX_REMOTE_SPEED);
  if (!pos || !frame || !wish || !velocity || !Number.isFinite(raw.yaw)) return null;

  const quaternion = new T.Quaternion(...frame);
  if (quaternion.lengthSq() < 1e-8) return null;
  quaternion.normalize();
  return {
    active: raw.active === true,
    pos: new T.Vector3(...pos),
    frame: quaternion,
    wish: new T.Vector3(...wish),
    yaw: raw.yaw,
    velocity: new T.Vector3(...velocity),
    ground: raw.ground === true,
    onWall: raw.onWall === true,
    kick: Number.isFinite(raw.kick) ? T.MathUtils.clamp(raw.kick, 0, 1) : 0,
    sprinting: raw.sprinting === true,
  };
}

function emptyState() {
  return {
    active: false,
    pos: new T.Vector3(),
    frame: new T.Quaternion(),
    wish: new T.Vector3(),
    yaw: 0,
    velocity: new T.Vector3(),
    ground: false,
    onWall: false,
    kick: 0,
    sprinting: false,
  };
}

function serialiseState(state) {
  return {
    active: state.active === true,
    pos: state.pos.toArray(),
    frame: state.frame.toArray(),
    wish: state.wish.toArray(),
    yaw: state.yaw,
    velocity: state.velocity.toArray(),
    ground: state.ground === true,
    onWall: state.onWall === true,
    kick: state.kick,
    sprinting: state.sprinting === true,
  };
}

function playersLabel(count) {
  const lastTwo = count % 100;
  const last = count % 10;
  const noun = lastTwo >= 11 && lastTwo <= 14 ? 'игроков'
    : last === 1 ? 'игрок'
      : last >= 2 && last <= 4 ? 'игрока' : 'игроков';
  return `${count} ${noun}`;
}

export function createMultiplayer(world, createAvatar, onStatus = () => {}) {
  const remotes = new Map();
  let socket = null;
  let playerId = null;
  let lastSentAt = 0;
  let retryTimer = 0;
  let stopped = false;

  function report(text, connected = false) {
    onStatus(text, connected);
  }

  function refreshStatus() {
    if (socket?.readyState === WebSocket.OPEN && playerId) {
      report(`Мультиплеер: онлайн · ${playersLabel(remotes.size + 1)}`, true);
    }
  }

  function removeRemote(id) {
    const player = remotes.get(id);
    if (!player) return;
    player.avatar.destroy?.();
    remotes.delete(id);
    refreshStatus();
  }

  function clearRemotes() {
    for (const player of remotes.values()) player.avatar.destroy?.();
    remotes.clear();
  }

  function applyRemoteState(id, state) {
    if (!id || id === playerId || !state) return;
    let player = remotes.get(id);
    if (!player) {
      const target = state || emptyState();
      player = {
        avatar: createAvatar(world),
        target,
        pos: target.pos.clone(),
        frame: target.frame.clone(),
        wish: target.wish.clone(),
        yaw: target.yaw,
        velocity: target.velocity.clone(),
        hasState: true,
      };
      remotes.set(id, player);
      refreshStatus();
      return;
    }

    player.target = state;
    if (!player.hasState) {
      player.pos.copy(state.pos);
      player.frame.copy(state.frame);
      player.wish.copy(state.wish);
      player.yaw = state.yaw;
      player.velocity.copy(state.velocity);
      player.hasState = true;
    }
  }

  function onMessage(data) {
    let message;
    try {
      message = JSON.parse(data);
    } catch {
      return;
    }
    if (!message || typeof message !== 'object') return;

    if (message.type === 'welcome' && typeof message.id === 'string') {
      playerId = message.id;
      for (const remote of message.players || []) {
        applyRemoteState(remote.id, parseState(remote.state));
      }
      refreshStatus();
    } else if (message.type === 'join' && typeof message.id === 'string') {
      if (message.id !== playerId && !remotes.has(message.id)) {
        const placeholder = emptyState();
        remotes.set(message.id, {
          avatar: createAvatar(world),
          target: placeholder,
          pos: placeholder.pos.clone(),
          frame: placeholder.frame.clone(),
          wish: placeholder.wish.clone(),
          yaw: 0,
          velocity: placeholder.velocity.clone(),
          hasState: false,
        });
        refreshStatus();
      }
    } else if (message.type === 'state' && typeof message.id === 'string') {
      applyRemoteState(message.id, parseState(message.state));
    } else if (message.type === 'leave' && typeof message.id === 'string') {
      removeRemote(message.id);
    } else if (message.type === 'error') {
      report(`Мультиплеер: ${message.message || 'сервер отказал в подключении'}`);
    }
  }

  function scheduleReconnect() {
    if (stopped || retryTimer) return;
    retryTimer = setTimeout(() => {
      retryTimer = 0;
      connect();
    }, RECONNECT_DELAY_MS);
  }

  function connect() {
    if (stopped) return;
    if (typeof WebSocket === 'undefined' || !location.host) {
      report('Мультиплеер: нужен браузер с поддержкой WebSocket');
      scheduleReconnect();
      return;
    }

    const protocol = location.protocol === 'https:' ? 'wss:' : 'ws:';
    report('Мультиплеер: подключение к серверу…');
    try {
      socket = new WebSocket(`${protocol}//${location.host}${ENDPOINT}`);
    } catch {
      socket = null;
      report('Мультиплеер: сервер недоступен — запусти start.py');
      scheduleReconnect();
      return;
    }
    const currentSocket = socket;
    currentSocket.onopen = () => refreshStatus();
    currentSocket.onmessage = event => onMessage(event.data);
    currentSocket.onerror = () => currentSocket.close();
    currentSocket.onclose = () => {
      if (socket !== currentSocket) return;
      socket = null;
      playerId = null;
      clearRemotes();
      report('Мультиплеер: нет связи — проверь сервер и Radmin VPN');
      scheduleReconnect();
    };
  }

  function update(dt, localState) {
    const now = performance.now();
    if (socket?.readyState === WebSocket.OPEN && playerId && now - lastSentAt >= SEND_INTERVAL_MS) {
      try {
        socket.send(JSON.stringify({ type: 'state', state: serialiseState(localState) }));
        lastSentAt = now;
      } catch {
        socket.close();
      }
    }

    const blend = 1 - Math.exp(-12 * Math.min(dt, 0.1));
    for (const player of remotes.values()) {
      const target = player.target;
      if (player.hasState) {
        player.pos.lerp(target.pos, blend);
        player.frame.slerp(target.frame, blend).normalize();
        player.wish.lerp(target.wish, blend);
        player.velocity.lerp(target.velocity, blend);
        const yawDelta = Math.atan2(Math.sin(target.yaw - player.yaw), Math.cos(target.yaw - player.yaw));
        player.yaw += yawDelta * blend;
        player.avatar.update(cloneState({ ...target, pos: player.pos, frame: player.frame, wish: player.wish, velocity: player.velocity, yaw: player.yaw, dt }));
      } else {
        player.avatar.update({ active: false, dt });
      }
    }
  }

  function close() {
    stopped = true;
    clearTimeout(retryTimer);
    retryTimer = 0;
    const closingSocket = socket;
    socket = null;
    closingSocket?.close();
    clearRemotes();
    report('Мультиплеер: отключено');
  }

  connect();
  window.addEventListener('pagehide', close, { once: true });
  return { update, close };
}
