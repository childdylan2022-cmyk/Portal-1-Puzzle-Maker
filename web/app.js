const COLS = 16, ROWS = 12, CELLPX = 40;
let design = { name: "My First Test Chamber", pieces: [] };
let tool = "select";
let selected = null;
let hover = null;
let busy = false;

const TOOLS = [
  { type: "select",   label: "Select",        color: "#93a6b8", icon: "▣" },
  { type: "start",    label: "Player Start",  color: "#43d6a0", icon: "P" },
  { type: "wall",     label: "Portal Panel",  color: "#e6f0f7", icon: "W" },
  { type: "metal",    label: "Metal Block",   color: "#7b8b99", icon: "M" },
  { type: "button",   label: "Pedestal Button",color: "#ffb347", icon: "B" },
  { type: "cube",     label: "Cube",          color: "#ffd166", icon: "C" },
  { type: "turret",   label: "Turret",        color: "#ff6b6b", icon: "T" },
  { type: "ball",     label: "Ball Launcher", color: "#ff8c42", icon: "E" },
  { type: "door",     label: "Door",          color: "#9b8cff", icon: "D" },
  { type: "exit",     label: "Exit",          color: "#5fd6e8", icon: "X" },
  { type: "goo",      label: "Goo Pit",       color: "#7cff5e", icon: "G" },
  { type: "fizzler",  label: "Fizzler",       color: "#5fffb0", icon: "F" },
  { type: "detector", label: "Portal Detector",color: "#4fc3f7", icon: "◉" },
  { type: "light",    label: "Light",         color: "#fff3a0", icon: "L" },
  { type: "erase",    label: "Erase",         color: "#cc6666", icon: "×" },
];
const TINFO = Object.fromEntries(TOOLS.map(t => [t.type, t]));
const LINKABLE = ["door", "turret", "ball"];
const canvas = document.getElementById("grid");
const ctx = canvas.getContext("2d");
const $ = id => document.getElementById(id);

function status(msg, kind) {
  const el = $("status");
  el.textContent = msg;
  el.className = "status " + (kind || "");
}

function buildPalette() {
  const host = $("palette");
  host.innerHTML = "";
  for (const t of TOOLS) {
    const d = document.createElement("div");
    d.className = "tool" + (t.type === tool ? " active" : "");
    d.innerHTML = '<div class="swatch" style="background:' + t.color + '">' + t.icon + '</div><div class="lbl">' + t.label + '</div>';
    d.onclick = () => { tool = t.type; buildPalette(); };
    host.appendChild(d);
  }
}

function nextId() {
  return design.pieces.reduce((m, p) => Math.max(m, Number(p.id) || 0), 0) + 1;
}
function pieceAt(col, row) {
  return design.pieces.find(p => p.col === col && p.row === row);
}
function byId(id) {
  return design.pieces.find(p => Number(p.id) === Number(id));
}

function place(col, row) {
  if (tool === "select") {
    const p = pieceAt(col, row);
    selected = p ? p.id : null;
    renderProps();
    return;
  }
  if (tool === "erase") {
    design.pieces = design.pieces.filter(p => !(p.col === col && p.row === row));
    if (selected && !byId(selected)) selected = null;
    renderProps(); render();
    return;
  }
  const existing = pieceAt(col, row);
  if (tool === "start") {
    design.pieces = design.pieces.filter(p => p.type !== "start");
  } else if (existing) {
    design.pieces = design.pieces.filter(p => p !== existing);
  }
  const p = { id: nextId(), type: tool, col, row, rot: 0 };
  if (tool === "button" || tool === "detector") {
    const first = design.pieces.find(x => LINKABLE.includes(x.type));
    p.link = first ? first.id : null;
  }
  if (tool === "start") p.rot = 0;
  design.pieces.push(p);
  selected = p.id;
  renderProps(); render();
}

function roundRect(x, y, w, h, r) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.arcTo(x + w, y, x + w, y + h, r);
  ctx.arcTo(x + w, y + h, x, y + h, r);
  ctx.arcTo(x, y + h, x, y, r);
  ctx.arcTo(x, y, x + w, y, r);
  ctx.closePath();
}

function render() {
  ctx.fillStyle = "#0b1119";
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.strokeStyle = "#1b2836";
  ctx.lineWidth = 1;
  for (let c = 0; c <= COLS; c++) {
    ctx.beginPath(); ctx.moveTo(c * CELLPX + .5, 0); ctx.lineTo(c * CELLPX + .5, ROWS * CELLPX); ctx.stroke();
  }
  for (let r = 0; r <= ROWS; r++) {
    ctx.beginPath(); ctx.moveTo(0, r * CELLPX + .5); ctx.lineTo(COLS * CELLPX, r * CELLPX + .5); ctx.stroke();
  }
  if (hover && !busy) {
    ctx.fillStyle = "rgba(95,214,232,.10)";
    ctx.fillRect(hover.col * CELLPX, hover.row * CELLPX, CELLPX, CELLPX);
  }
  ctx.setLineDash([4, 3]);
  ctx.lineWidth = 1.5;
  for (const p of design.pieces) {
    if (!p.link || !["button", "detector"].includes(p.type)) continue;
    const target = byId(p.link);
    if (!target) continue;
    ctx.strokeStyle = TINFO[p.type].color;
    ctx.beginPath();
    ctx.moveTo((p.col + .5) * CELLPX, (p.row + .5) * CELLPX);
    ctx.lineTo((target.col + .5) * CELLPX, (target.row + .5) * CELLPX);
    ctx.stroke();
  }
  ctx.setLineDash([]);
  for (const p of design.pieces) {
    const info = TINFO[p.type] || { color: "#ccc", icon: "?" };
    const x = p.col * CELLPX + 3, y = p.row * CELLPX + 3, s = CELLPX - 6;
    ctx.fillStyle = info.color + (Number(p.id) === Number(selected) ? "" : "cc");
    roundRect(x, y, s, s, 5); ctx.fill();
    if (Number(p.id) === Number(selected)) {
      ctx.strokeStyle = "#fff"; ctx.lineWidth = 2; roundRect(x, y, s, s, 5); ctx.stroke();
    }
    ctx.fillStyle = "#101820";
    ctx.font = "bold 15px Segoe UI";
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText(info.icon, x + s / 2, y + s / 2 + 1);
    if (Number(p.rot)) {
      ctx.font = "9px Segoe UI";
      ctx.fillText(String(p.rot) + "°", x + s / 2, y + s - 6);
    }
  }
}

function renderProps() {
  const host = $("props");
  const p = byId(selected);
  if (!p) {
    host.innerHTML = '<p class="hint">Select a piece with the <b>Select</b> tool to edit it. Right-click a piece to delete it.</p>';
    return;
  }
  const info = TINFO[p.type] || { label: p.type };
  let html = '<span class="pill">' + info.label.toUpperCase() + '</span>';
  html += '<label>POSITION</label><input value="col ' + p.col + ', row ' + p.row + '" disabled>';
  html += '<label>ROTATION</label><div class="rots">';
  for (const r of [0, 90, 180, 270]) {
    html += '<button class="rot ' + (Number(p.rot) === r ? "on" : "") + '" data-r="' + r + '">' + r + '°</button>';
  }
  html += '</div>';
  if (["button", "detector"].includes(p.type)) {
    html += '<label>LINKED TO</label><select id="linkSel"><option value="">— none —</option>';
    for (const t of design.pieces) {
      if (!LINKABLE.includes(t.type) || Number(t.id) === Number(p.id)) continue;
      html += '<option value="' + t.id + '"' + (Number(p.link) === Number(t.id) ? " selected" : "") + '>' + TINFO[t.type].label + ' #' + t.id + ' (' + t.col + ',' + t.row + ')</option>';
    }
    html += '</select>';
  }
  html += '<button class="btn danger" id="delPiece">DELETE PIECE</button>';
  host.innerHTML = html;
  host.querySelectorAll(".rot").forEach(b => b.onclick = () => {
    p.rot = Number(b.dataset.r); renderProps(); render();
  });
  const ls = $("linkSel");
  if (ls) ls.onchange = () => { p.link = ls.value ? Number(ls.value) : null; render(); };
  $("delPiece").onclick = () => {
    design.pieces = design.pieces.filter(x => x !== p);
    selected = null; renderProps(); render();
  };
}

function syncName() { design.name = $("chamberName").value || "Untitled Chamber"; }

async function api(path, opts) {
  const r = await fetch(path, opts);
  return r.json();
}
function jsonPost(path, obj) {
  return api(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(obj) });
}

async function save() {
  syncName();
  const r = await jsonPost("/api/save", { name: design.name, design: design });
  status(r.ok ? 'Saved "' + r.name + '".' : "Save failed.", r.ok ? "ok" : "err");
}

async function loadList() {
  const r = await api("/api/designs");
  const c = $("modalContent");
  c.innerHTML = "<h2>LOAD CHAMBER</h2>" + (r.designs.length ? "" : '<p class="hint">No saved chambers yet.</p>');
  for (const name of r.designs) {
    const d = document.createElement("div");
    d.className = "design-item";
    d.innerHTML = "<span>" + name + "</span>";
    const b = document.createElement("button");
    b.textContent = "Load";
    b.onclick = async () => {
      const got = await api("/api/design?name=" + encodeURIComponent(name));
      if (got && got.pieces) {
        design = got; $("chamberName").value = design.name || name;
        selected = null; renderProps(); render(); $("modal").classList.add("hidden");
        status('Loaded "' + name + '".');
      }
    };
    d.appendChild(b); c.appendChild(d);
  }
  $("modal").classList.remove("hidden");
}

function showHelp() {
  $("modalContent").innerHTML = "<h2>HOW TO USE</h2>" +
    "<p>This is a puzzle maker for <b>Portal 1</b>. Pick a piece, click the grid to place it, then press <b>TEST CHAMBER</b>.</p>" +
    "<ul><li><b>Select</b> tool: click a piece to edit rotation and its link target.</li>" +
    "<li><b>Right-click</b> any piece to delete it, or use the Erase tool.</li>" +
    "<li><b>Pedestal Buttons</b> and <b>Portal Detectors</b> link to Doors, Turrets and Ball Launchers. Put a Cube on a button to hold it down.</li>" +
    "<li><b>Exit</b> ends the test when the player walks through the open doorway.</li>" +
    "<li><b>Save / Load</b> stores designs in <code>portal/custom/ppm/designs</code>.</li>" +
    "<li><b>TEST CHAMBER</b> compiles a real Portal map with VBSP/VVIS/VRAD and launches the game.</li></ul>" +
    '<p class="hint">Tip: build walls to guide portals, put a goo pit under a turret, and use detectors as portal-based switches.</p>';
  $("modal").classList.remove("hidden");
}

async function test() {
  if (busy) return;
  syncName();
  busy = true;
  status("Compiling chamber with VBSP → VVIS → VRAD…");
  const btn = $("btnTest"); btn.disabled = true; btn.textContent = "COMPILING…";
  try {
    const r = await jsonPost("/api/test", { design: design });
    if (r.ok) {
      status("Compiled and launched Portal. Solve your chamber!", "ok");
      $("logbox").textContent = r.log || "";
      $("logbox").classList.remove("hidden");
    } else {
      status("Build failed: " + (r.error || "unknown error"), "err");
      $("logbox").textContent = r.log || "";
      $("logbox").classList.remove("hidden");
    }
  } catch (e) {
    status("Could not reach the server: " + e, "err");
  } finally {
    busy = false; btn.disabled = false; btn.textContent = "▶ TEST CHAMBER";
    render();
  }
}

function init() {
  buildPalette();
  canvas.addEventListener("mousemove", e => {
    const b = canvas.getBoundingClientRect();
    const col = Math.floor((e.clientX - b.left) * canvas.width / b.width / CELLPX);
    const row = Math.floor((e.clientY - b.top) * canvas.height / b.height / CELLPX);
    hover = (col >= 0 && col < COLS && row >= 0 && row < ROWS) ? { col: col, row: row } : null;
    render();
  });
  canvas.addEventListener("mouseleave", () => { hover = null; render(); });
  canvas.addEventListener("mousedown", e => {
    const b = canvas.getBoundingClientRect();
    const col = Math.floor((e.clientX - b.left) * canvas.width / b.width / CELLPX);
    const row = Math.floor((e.clientY - b.top) * canvas.height / b.height / CELLPX);
    if (col < 0 || col >= COLS || row < 0 || row >= ROWS) return;
    if (e.button === 2) {
      design.pieces = design.pieces.filter(p => !(p.col === col && p.row === row));
      if (selected && !byId(selected)) selected = null;
      renderProps(); render();
    } else place(col, row);
  });
  canvas.addEventListener("contextmenu", e => e.preventDefault());

  $("btnNew").onclick = async () => {
    design = await api("/api/new");
    $("chamberName").value = design.name;
    selected = null; renderProps(); render(); status("New chamber.");
  };
  $("btnSave").onclick = save;
  $("btnLoad").onclick = loadList;
  $("btnHelp").onclick = showHelp;
  $("btnTest").onclick = test;
  $("modalClose").onclick = () => $("modal").classList.add("hidden");
  $("modal").onclick = e => { if (e.target === $("modal")) $("modal").classList.add("hidden"); };
  $("chamberName").oninput = syncName;

  fetch("/api/new").then(r => r.json()).then(d => {
    design = d; $("chamberName").value = d.name; render();
    status("Ready. Example chamber loaded — press TEST CHAMBER.");
  });
}
init();