// ============ BLS Bot Panel — istemci mantığı ============
const API = (window.BLS_API || "").replace(/\/$/, "");
let token = localStorage.getItem("bls_token") || "";
let ws = null;

// ---------- Yardımcılar ----------
async function api(path, opts = {}) {
  const headers = opts.headers || {};
  if (token) headers["Authorization"] = "Bearer " + token;
  if (opts.body && !(opts.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(API + path, { ...opts, headers });
  if (res.status === 401) { logout(); throw new Error("Yetki yok"); }
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail || "Hata");
  return res.status === 204 ? null : res.json();
}

function show(id) { document.getElementById(id).classList.remove("hidden"); }
function hide(id) { document.getElementById(id).classList.add("hidden"); }

// ---------- Auth ----------
async function doLogin() {
  const password = document.getElementById("passwordInput").value;
  const err = document.getElementById("loginError");
  try {
    const res = await fetch(API + "/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    if (!res.ok) throw new Error("Hatalı şifre");
    const data = await res.json();
    token = data.token;
    localStorage.setItem("bls_token", token);
    enterDashboard();
  } catch (e) {
    err.textContent = "Giriş başarısız: " + e.message;
    err.classList.remove("hidden");
  }
}

function logout() {
  token = "";
  localStorage.removeItem("bls_token");
  if (ws) { ws.close(); ws = null; }
  hide("dashView"); show("loginView");
}

function enterDashboard() {
  hide("loginView"); show("dashView");
  loadProfiles(); loadSettings(); connectWS(); pollStatus();
}

// ---------- Sekmeler ----------
function showTab(name) {
  ["profiles", "monitor", "settings"].forEach(t => {
    document.getElementById("tab-" + t).classList.toggle("hidden", t !== name);
  });
  document.querySelectorAll(".tab-btn").forEach(b => {
    const active = b.dataset.tab === name;
    b.classList.toggle("border-blue-600", active);
    b.classList.toggle("text-blue-600", active);
    b.classList.toggle("border-transparent", !active);
    b.classList.toggle("text-slate-500", !active);
  });
}

// ---------- Profiller ----------
async function loadProfiles() {
  const list = document.getElementById("profileList");
  try {
    const profiles = await api("/api/profiles");
    if (!profiles.length) {
      list.innerHTML = `<p class="text-slate-400 text-sm col-span-2">Henüz profil yok. "Yeni Profil" ile ekle.</p>`;
      return;
    }
    list.innerHTML = profiles.map(p => `
      <div class="bg-white rounded-xl p-4 shadow-sm" data-pid="${p.id}">
        <div class="flex justify-between items-start">
          <div>
            <div class="font-semibold">${esc(p.name || p.first_name || "İsimsiz")}</div>
            <div class="text-xs text-slate-500">${esc(p.email || "")}</div>
            <div class="text-xs text-slate-400">${esc(p.target_city || "")} · ${esc(p.visa_type || "")}</div>
          </div>
          <span class="status-badge text-xs px-2 py-1 rounded-full ${p.active ? 'bg-green-100 text-green-700' : 'bg-slate-200 text-slate-500'}">
            ${p.active ? 'Aktif' : 'Pasif'}
          </span>
        </div>
        <div class="text-xs mt-2 text-slate-600 status-text">—</div>
        <div class="flex gap-2 mt-3 text-xs">
          <button onclick="startOne('${p.id}')" class="bg-green-600 text-white rounded px-2 py-1">Başlat</button>
          <button onclick="stopOne('${p.id}')" class="bg-red-600 text-white rounded px-2 py-1">Durdur</button>
          <button onclick="editProfile('${p.id}')" class="bg-slate-200 rounded px-2 py-1">Düzenle</button>
          <button onclick="delProfile('${p.id}')" class="text-red-500 ml-auto">Sil</button>
        </div>
      </div>`).join("");
  } catch (e) { list.innerHTML = `<p class="text-red-500 text-sm">${e.message}</p>`; }
}

let editing = null;
function openProfileModal() {
  editing = null;
  document.getElementById("modalTitle").textContent = "Yeni Profil";
  ["name","first_name","last_name","email","phone","birth_date","passport_no","passport_type",
   "ppt_issue_date","ppt_expiry_date","ppt_issue_place","visa_category","visa_type","target_city"]
    .forEach(f => document.getElementById("p_" + f).value = "");
  document.getElementById("p_id").value = "";
  document.getElementById("p_photo").value = "";
  show("profileModal");
}
function closeProfileModal() { hide("profileModal"); }

async function editProfile(id) {
  const profiles = await api("/api/profiles");
  const p = profiles.find(x => x.id === id);
  if (!p) return;
  editing = id;
  document.getElementById("modalTitle").textContent = "Profili Düzenle";
  document.getElementById("p_id").value = id;
  ["name","first_name","last_name","email","phone","birth_date","passport_no","passport_type",
   "ppt_issue_date","ppt_expiry_date","ppt_issue_place","visa_category","visa_type","target_city"]
    .forEach(f => document.getElementById("p_" + f).value = p[f] || "");
  show("profileModal");
}

async function saveProfile() {
  const body = {};
  ["name","first_name","last_name","email","phone","birth_date","passport_no","passport_type",
   "ppt_issue_date","ppt_expiry_date","ppt_issue_place","visa_category","visa_type","target_city"]
    .forEach(f => { const v = document.getElementById("p_" + f).value.trim(); if (v) body[f] = v; });
  try {
    let prof;
    if (editing) prof = await api("/api/profiles/" + editing, { method: "PUT", body });
    else prof = await api("/api/profiles", { method: "POST", body });

    // Fotoğraf varsa yükle
    const file = document.getElementById("p_photo").files[0];
    if (file) {
      const fd = new FormData(); fd.append("file", file);
      await api("/api/profiles/" + prof.id + "/photo", { method: "POST", body: fd });
    }
    closeProfileModal(); loadProfiles();
  } catch (e) { alert("Kayıt hatası: " + e.message); }
}

async function delProfile(id) {
  if (!confirm("Profil silinsin mi?")) return;
  await api("/api/profiles/" + id, { method: "DELETE" });
  loadProfiles();
}

// ---------- Bot kontrol ----------
async function startOne(id) { await api("/api/bot/start", { method: "POST", body: { profile_id: id } }); pollStatus(); }
async function stopOne(id) { await api("/api/bot/stop", { method: "POST", body: { profile_id: id } }); pollStatus(); }
async function startAll() { await api("/api/bot/start", { method: "POST", body: {} }); pollStatus(); }
async function stopAll() { await api("/api/bot/stop", { method: "POST", body: {} }); pollStatus(); }

async function pollStatus() {
  try {
    const s = await api("/api/status");
    const badge = document.getElementById("globalStatus");
    badge.textContent = s.any_running ? "Çalışıyor" : "Beklemede";
    badge.className = "text-xs px-2 py-1 rounded-full " + (s.any_running ? "bg-green-100 text-green-700" : "bg-slate-200");
    Object.entries(s.sessions || {}).forEach(([pid, info]) => {
      const card = document.querySelector(`[data-pid="${pid}"] .status-text`);
      if (card) card.textContent = info.status;
    });
  } catch (e) {}
}
setInterval(() => { if (token) pollStatus(); }, 4000);

// ---------- Ayarlar ----------
async function loadSettings() {
  try {
    const s = await api("/api/settings");
    document.getElementById("set_interval").value = s.check_interval_seconds || 15;
    document.getElementById("set_city").value = s.target_city || "Istanbul";
    document.getElementById("set_retries").value = s.max_retries || 3;
    document.getElementById("set_autobook").checked = String(s.auto_book) === "true";
    document.getElementById("configStatus").innerHTML =
      `<div>Proxy: ${s._proxy_configured ? '🟢 Tanımlı' : '🔴 Tanımlı değil'}</div>
       <div>CapSolver: ${s._capsolver_configured ? '🟢 Tanımlı' : '🔴 Tanımlı değil'}</div>`;
  } catch (e) {}
}

async function saveSettings() {
  const body = {
    check_interval_seconds: parseInt(document.getElementById("set_interval").value),
    target_city: document.getElementById("set_city").value,
    max_retries: parseInt(document.getElementById("set_retries").value),
    auto_book: document.getElementById("set_autobook").checked,
  };
  await api("/api/settings", { method: "PUT", body });
  alert("Ayarlar kaydedildi.");
}

// ---------- WebSocket canlı log ----------
function connectWS() {
  if (!token) return;
  const wsUrl = API.replace(/^http/, "ws") + "/ws/logs?token=" + encodeURIComponent(token);
  ws = new WebSocket(wsUrl);
  ws.onmessage = (ev) => {
    const e = JSON.parse(ev.data);
    if (e.type === "log") addLog(e.message, e.level);
    else if (e.type === "status") { addLog(`[${e.profile}] » ${e.status}`, "STATUS"); pollStatus(); }
    else if (e.type === "slot") addLog(`🟢 SLOT: ${e.profile} → ${JSON.stringify(e.slots)}`, "SLOT");
  };
  ws.onclose = () => { if (token) setTimeout(connectWS, 3000); };
}

function addLog(msg, level) {
  const box = document.getElementById("logBox");
  const colors = { ERROR: "text-red-400", WARNING: "text-yellow-400", SLOT: "text-green-400",
                   STATUS: "text-blue-400", INFO: "text-slate-200" };
  const t = new Date().toLocaleTimeString("tr-TR");
  const div = document.createElement("div");
  div.className = "log-line " + (colors[level] || "text-slate-200");
  div.textContent = `${t}  ${msg}`;
  box.appendChild(div);
  if (box.children.length > 500) box.removeChild(box.firstChild);
  box.scrollTop = box.scrollHeight;
}
function clearLog() { document.getElementById("logBox").innerHTML = ""; }

function esc(s) { return String(s).replace(/[&<>"]/g, c => ({ "&":"&amp;","<":"&lt;",">":"&gt;","\"":"&quot;" }[c])); }

// ---------- Başlangıç ----------
if (token) enterDashboard(); else show("loginView");
