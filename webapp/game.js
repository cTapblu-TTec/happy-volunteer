let AUTH_TOKEN = null;
let WORLD_STATE = null;
let WS = null;
let CURRENT_WALL_PLOT_ID = null;
const PLAYER_SPRITES = {};

async function apiFetch(url, options = {}) {
  const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
  if (AUTH_TOKEN) headers["Authorization"] = `Bearer ${AUTH_TOKEN}`;
  const res = await fetch(url, { ...options, headers });
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Ошибка запроса");
  return res.json();
}

async function tryAutoLogin() {
  const tgInit = window.Telegram?.WebApp?.initData;
  if (tgInit) {
    window.Telegram.WebApp.expand();
    try {
      const data = await apiFetch("/api/v1/auth/telegram", {
        method: "POST",
        body: JSON.stringify({ init_data: tgInit }),
      });
      return startSession(data);
    } catch (e) {
      document.getElementById("login-err").textContent = e.message;
    }
  }
}

document.getElementById("login-btn").onclick = async () => {
  const code = document.getElementById("code-input").value.trim();
  const errEl = document.getElementById("login-err");
  errEl.textContent = "";
  try {
    const data = await apiFetch("/api/v1/auth/code", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    await startSession(data);
  } catch (e) {
    errEl.textContent = e.message;
  }
};

async function startSession(authData) {
  AUTH_TOKEN = authData.access_token;
  document.getElementById("login-overlay").style.display = "none";
  document.getElementById("hud").style.display = "flex";
  document.getElementById("hud-user").textContent = `🛵 ${authData.name}`;
  document.getElementById("hud-coins").textContent = `🪙 ${authData.coins_balance}`;

  WORLD_STATE = await apiFetch("/api/v1/world/state");
  initPhaser();
  connectWebSocket();
}

function connectWebSocket() {
  const proto = location.protocol === "https:" ? "wss:" : "ws:";
  WS = new WebSocket(`${proto}//${location.host}/ws/world?token=${AUTH_TOKEN}`);
  WS.onmessage = (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.type === "player_moved" && PLAYER_SPRITES[msg.user_id]) {
      moveAvatar(PLAYER_SPRITES[msg.user_id], msg.x, msg.y, msg.duration_ms);
    } else if (msg.type === "player_online" && PLAYER_SPRITES[msg.user_id]) {
      PLAYER_SPRITES[msg.user_id].container.setAlpha(1);
    } else if (msg.type === "player_offline" && PLAYER_SPRITES[msg.user_id]) {
      PLAYER_SPRITES[msg.user_id].container.setAlpha(0.65);
    } else if (msg.type === "new_wall_post" && msg.post.plot_id === CURRENT_WALL_PLOT_ID) {
      renderWallPost(msg.post, true);
    }
  };
}

function initPhaser() {
  new Phaser.Game({
    type: Phaser.AUTO,
    parent: "game-container",
    width: window.innerWidth,
    height: window.innerHeight,
    backgroundColor: "#4ade80",
    scene: { preload, create },
  });
}

function preload() {
  // Процедурная текстура пыли из-под колес и базового самоката с волонтером
  const g = this.make.graphics({ x: 0, y: 0, add: false });
  g.fillStyle(0xffffff, 0.8);
  g.fillCircle(4, 4, 4);
  g.generateTexture("dust", 8, 8);
  g.clear();

  // Самокат + фигурка волонтера (ракурс 3/4)
  g.fillStyle(0x1e293b, 1);
  g.fillCircle(14, 44, 6); g.fillCircle(42, 44, 6); // Колеса
  g.fillStyle(0x38bdf8, 1);
  g.fillRect(14, 40, 28, 4); g.fillRect(38, 16, 4, 26); // Дека и руль
  g.fillStyle(0x2563eb, 1);
  g.fillRoundedRect(20, 20, 14, 20, 5); // Куртка
  g.fillStyle(0xfde68a, 1);
  g.fillCircle(27, 13, 7); // Голова
  g.generateTexture("scooter_avatar", 56, 54);
}

function create() {
  const scene = this;
  scene.cameras.main.setBounds(0, 0, 2400, 1800);

  // Дорожки квартала
  const road = scene.add.graphics();
  road.fillStyle(0x94a3b8, 1);
  for (let r = 0; r < 5; r++) road.fillRect(80, 300 + r * 280, 2240, 44);
  road.fillRect(140, 120, 44, 1500);

  // Отрисовка участков волонтеров
  WORLD_STATE.plots.forEach((plot) => {
    const isMine = plot.user_id === WORLD_STATE.me.user_id;
    scene.add.rectangle(plot.house_x, plot.house_y, 240, 160, isMine ? 0xfef08a : 0xe2e8f0)
      .setStrokeStyle(3, isMine ? 0xeab308 : 0x64748b);
    scene.add.rectangle(plot.house_x, plot.house_y - 15, 110, 75, isMine ? 0xf97316 : 0x3b82f6);
    scene.add.text(plot.house_x, plot.house_y + 38, plot.owner_name, {
      fontSize: "14px", fontStyle: "bold", color: "#0f172a",
    }).setOrigin(0.5);

    const wallBtn = scene.add.text(plot.house_x, plot.house_y - 68, "🧱 Стена", {
      fontSize: "13px", backgroundColor: "#4a76a8", color: "#fff", padding: { x: 8, y: 4 },
    }).setOrigin(0.5).setInteractive({ useHandCursor: true });

    wallBtn.on("pointerdown", (p) => { p.event.stopPropagation(); openWall(plot); });
  });

  // Игроки (онлайн + припаркованные оффлайн)
  WORLD_STATE.players.forEach((pl) => {
    const cont = scene.add.container(pl.x, pl.y);
    const sprite = scene.add.sprite(0, 0, "scooter_avatar");
    const label = scene.add.text(0, -36, pl.name, {
      fontSize: "13px", backgroundColor: "rgba(15,23,42,0.75)", color: "#fff", padding: { x: 6, y: 2 },
    }).setOrigin(0.5);
    const dust = scene.add.particles(0, 20, "dust", {
      speed: { min: 10, max: 30 }, scale: { start: 0.8, end: 0 }, lifespan: 350, emitting: false,
    });
    cont.add([dust, sprite, label]);
    if (!pl.online) cont.setAlpha(0.65);

    PLAYER_SPRITES[pl.user_id] = { scene, container: cont, sprite, dust };
    if (pl.user_id === WORLD_STATE.me.user_id) {
      scene.cameras.main.startFollow(cont, true, 0.08, 0.08);
    }
  });

  // Клик по карте -> отправка координат на сервер
  scene.input.on("pointerdown", (pointer) => {
    if (WS && WS.readyState === WebSocket.OPEN) {
      WS.send(JSON.stringify({ type: "move", x: Math.round(pointer.worldX), y: Math.round(pointer.worldY) }));
    }
  });
}

function moveAvatar(obj, targetX, targetY, durationMs) {
  const { scene, container, sprite, dust } = obj;
  sprite.setFlipX(targetX < container.x);
  sprite.setAngle(targetX < container.x ? -6 : 6);
  dust.start();

  // Вибрация мотора при движении
  const rumble = scene.tweens.add({
    targets: sprite, scaleY: 0.94, duration: 90, yoyo: true, repeat: -1,
  });

  scene.tweens.killTweensOf(container);
  scene.tweens.add({
    targets: container,
    x: targetX,
    y: targetY,
    duration: durationMs,
    ease: "Sine.easeInOut",
    onComplete: () => {
      rumble.stop();
      sprite.setScale(1, 1).setAngle(0);
      dust.stop();
    },
  });
}

async function openWall(plot) {
  CURRENT_WALL_PLOT_ID = plot.id;
  document.getElementById("wall-title").textContent = `🧱 Стена: ${plot.owner_name}`;
  document.getElementById("wall-modal").style.display = "flex";
  const box = document.getElementById("wall-posts");
  box.innerHTML = "Загрузка...";
  const posts = await apiFetch(`/api/v1/world/plots/${plot.id}/wall`);
  box.innerHTML = "";
  posts.forEach((p) => renderWallPost(p, false));
}

function closeWall() {
  document.getElementById("wall-modal").style.display = "none";
  CURRENT_WALL_PLOT_ID = null;
}

function renderWallPost(post, prepend) {
  const box = document.getElementById("wall-posts");
  const el = document.createElement("div");
  el.className = "post-item";
  el.innerHTML = `<div class="post-author">${post.author_name}</div><div>${post.text}</div>`;
  prepend ? box.prepend(el) : box.append(el);
}

async function sendWallPost() {
  const inp = document.getElementById("wall-input");
  const text = inp.value.trim();
  if (!text || !CURRENT_WALL_PLOT_ID) return;
  inp.value = "";
  await apiFetch(`/api/v1/world/plots/${CURRENT_WALL_PLOT_ID}/wall`, {
    method: "POST",
    body: JSON.stringify({ text }),
  });
}

tryAutoLogin();
