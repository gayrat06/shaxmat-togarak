// Shaxmat to'garagi — mijoz (brauzer) qismi.
// Xavfsizlik qoidasi: foydalanuvchi matni faqat textContent orqali chiqariladi (innerHTML emas).
"use strict";

const state = { token: sessionStorage.getItem("token"), user: null, group: null, task: null, from: null };
const GLYPH = { k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟" };
const ROLE_NAME = { coach: "Murabbiy", student: "O'quvchi", parent: "Ota-ona" };
const $ = (id) => document.getElementById(id);

// ---------- Yordamchilar ----------
async function api(method, url, body) {
  const headers = { "Content-Type": "application/json" };
  if (state.token) headers.Authorization = "Bearer " + state.token;
  const res = await fetch(url, { method, headers, body: body ? JSON.stringify(body) : undefined });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && state.user) { logoutLocal(); }
  if (!res.ok) throw new Error(data.error || "Xato: " + res.status);
  return data;
}

function el(tag, text, cls) {
  const e = document.createElement(tag);
  if (text !== undefined && text !== null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}

let toastTimer;
function toast(msg, isError) {
  const t = $("toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.classList.add("hidden"), 3500);
}

function show(screen) {
  document.querySelectorAll(".screen").forEach((s) => s.classList.add("hidden"));
  $(screen).classList.remove("hidden");
}

function formData(form) { return Object.fromEntries(new FormData(form).entries()); }

function guard(fn) {
  return async (ev) => {
    if (ev && ev.preventDefault) ev.preventDefault();
    try { await fn(ev); } catch (e) { toast(e.message, true); }
  };
}

function fmt(dt) { return (dt || "").replace("T", " "); }

// ---------- Shaxmat taxtasi ----------
function parseFen(fen) {
  const [placement, turn] = fen.trim().split(/\s+/);
  const rows = placement.split("/");
  if (rows.length !== 8) throw new Error("FEN: 8 ta qator bo'lishi kerak");
  const board = rows.map((r) => {
    const row = [];
    for (const ch of r) {
      if (/[1-8]/.test(ch)) for (let i = 0; i < +ch; i++) row.push("");
      else if (/[pnbrqkPNBRQK]/.test(ch)) row.push(ch);
      else throw new Error("FEN: noma'lum belgi " + ch);
    }
    if (row.length !== 8) throw new Error("FEN: qatorda 8 ta katak bo'lishi kerak");
    return row;
  });
  return { board, turn: turn === "b" ? "b" : "w" };
}

function renderBoard(container, fen, interactive) {
  const { board, turn } = parseFen(fen);
  container.replaceChildren();
  const flip = turn === "b";
  for (let i = 0; i < 8; i++) {
    for (let j = 0; j < 8; j++) {
      const r = flip ? 7 - i : i, c = flip ? 7 - j : j;
      const square = "abcdefgh"[c] + (8 - r);
      const sq = el("div", null, "sq " + ((r + c) % 2 === 0 ? "l" : "d"));
      sq.dataset.square = square;
      const piece = board[r][c];
      if (piece) {
        const white = piece === piece.toUpperCase();
        sq.appendChild(el("span", GLYPH[piece.toLowerCase()], white ? "pw" : "pb"));
        sq.dataset.piece = piece;
      }
      if (j === 0 || i === 7) sq.appendChild(el("span", j === 0 && i === 7 ? square : (j === 0 ? String(8 - r) : "abcdefgh"[c]), "coord"));
      if (interactive) sq.addEventListener("click", () => onSquare(sq, turn));
      container.appendChild(sq);
    }
  }
}

function clearSelection() {
  state.from = null;
  document.querySelectorAll("#solve-board .sq.sel, #solve-board .sq.target")
    .forEach((s) => s.classList.remove("sel", "target"));
  $("solve-chosen").classList.add("hidden");
}

// D-02 tuzatish: katakni bosish urinishni darhol sarflamaydi — yurish tanlanadi,
// o'quvchi uni ko'rib, «Tekshirish» tugmasi bilan tasdiqlaydi (Nilsen: 3, 5-evristika).
function onSquare(sq, turn) {
  if ($("solve-submit").disabled) return;
  const piece = sq.dataset.piece;
  const own = piece && ((turn === "w") === (piece === piece.toUpperCase()));
  if (own) { clearSelection(); state.from = sq; sq.classList.add("sel"); return; }
  if (!state.from) return;
  document.querySelectorAll("#solve-board .sq.target").forEach((s) => s.classList.remove("target"));
  sq.classList.add("target");
  let move = state.from.dataset.square + sq.dataset.square;
  const p = state.from.dataset.piece.toLowerCase();
  if (p === "p" && /[18]$/.test(sq.dataset.square)) move += "q";
  $("solve-move").value = move;
  const chosen = $("solve-chosen");
  chosen.textContent = `Tanlangan yurish: ${move} — tasdiqlash uchun «Tekshirish»ni bosing`;
  chosen.classList.remove("hidden");
  $("solve-submit").focus();
}

// ---------- Kirish ----------
function logoutLocal() {
  state.token = null; state.user = null; state.group = null;
  sessionStorage.removeItem("token");
  $("userbox").classList.add("hidden");
  show("screen-auth");
}

async function afterLogin() {
  const { user } = await api("GET", "/api/me");
  state.user = user;
  $("user-name").textContent = user.full_name;
  $("user-role").textContent = ROLE_NAME[user.role];
  $("userbox").classList.remove("hidden");
  refreshBell();
  if (user.role === "coach") await openCoach();
  else if (user.role === "student") await openStudent();
  else await openParent();
}

// ---------- Murabbiy ----------
async function openCoach(selectId) {
  show("screen-coach");
  const { groups } = await api("GET", "/api/groups");
  const ul = $("coach-groups");
  ul.replaceChildren();
  groups.forEach((g) => {
    const li = el("li", g.name, "clickable" + (state.group && state.group.id === g.id ? " active" : ""));
    li.addEventListener("click", guard(() => selectCoachGroup(g)));
    ul.appendChild(li);
  });
  const target = groups.find((g) => g.id === (selectId || (state.group && state.group.id))) || groups[0];
  if (target) await selectCoachGroup(target);
}

async function selectCoachGroup(g) {
  state.group = g;
  document.querySelectorAll("#coach-groups li").forEach((li) => li.classList.toggle("active", li.textContent === g.name));
  $("coach-empty").classList.add("hidden");
  $("coach-group").classList.remove("hidden");
  $("coach-group-name").textContent = g.name;
  $("coach-group-code").textContent = g.join_code;
  await Promise.all([loadProgress(), loadLeader("coach-leader")]);
}

async function loadProgress() {
  const data = await api("GET", `/api/groups/${state.group.id}/progress`);
  const table = $("progress-table");
  table.replaceChildren();
  const head = el("tr");
  head.appendChild(el("th", "O'quvchi"));
  data.tasks.forEach((t) => head.appendChild(el("th", t.title)));
  table.appendChild(head);
  if (!data.students.length) {
    const tr = el("tr"); const td = el("td", "Hali o'quvchi yo'q. Guruh kodini o'quvchilarga bering.");
    td.colSpan = data.tasks.length + 1; tr.appendChild(td); table.appendChild(tr);
  }
  data.students.forEach((s) => {
    const tr = el("tr");
    tr.appendChild(el("td", s.full_name));
    data.tasks.forEach((t) => {
      const cell = data.cells[`${s.id}:${t.id}`];
      let td;
      if (!cell) td = el("td", "—", "muted");
      else if (cell.solved) td = el("td", `✔ ${cell.score} ball (${cell.attempts})`, "ok");
      else td = el("td", `✘ ${cell.attempts} urinish`, "no");
      tr.appendChild(td);
    });
    table.appendChild(tr);
  });
  // Davomat
  const day = $("att-day").value;
  const ul = $("att-list");
  ul.replaceChildren();
  data.students.forEach((s) => {
    const rec = data.attendance.find((a) => a.student_id === s.id && a.day === day);
    const li = el("li", null, "row-between");
    li.appendChild(el("span", s.full_name));
    const wrap = el("span");
    [["Keldi", true], ["Kelmadi", false]].forEach(([label, present]) => {
      const b = el("button", label, rec && !!rec.present === present ? "" : "ghost");
      b.style.marginLeft = "6px";
      b.addEventListener("click", guard(async () => {
        await api("POST", `/api/groups/${state.group.id}/attendance`, { student_id: s.id, day: $("att-day").value, present });
        await loadProgress();
      }));
      wrap.appendChild(b);
    });
    li.appendChild(wrap);
    ul.appendChild(li);
  });
}

async function loadLeader(tableId) {
  const { rows } = await api("GET", `/api/groups/${state.group.id}/leaderboard`);
  const table = $(tableId);
  table.replaceChildren();
  const head = el("tr");
  ["#", "O'quvchi", "Yechgan", "Ball"].forEach((h) => head.appendChild(el("th", h)));
  table.appendChild(head);
  rows.forEach((r) => {
    const tr = el("tr", null, state.user && r.student_id === state.user.id ? "ok" : "");
    [r.place, r.full_name, r.solved, r.score].forEach((v) => tr.appendChild(el("td", String(v))));
    table.appendChild(tr);
  });
}

function previewFen() {
  try { renderBoard($("task-preview"), $("task-fen").value, false); $("task-preview-err").textContent = ""; }
  catch (e) { $("task-preview-err").textContent = e.message; }
}

// ---------- O'quvchi ----------
async function loadSummary() {
  const { summary, groups } = await api("GET", "/api/dashboard");
  $("student-summary").classList.toggle("hidden", !groups.length);
  $("sum-solved").textContent = `${summary.solved} / ${summary.total}`;
  $("sum-score").textContent = summary.score;
  const g = groups.find((x) => state.group && x.id === state.group.id) || groups[0];
  $("sum-place").textContent = g && g.place ? `${g.place} / ${g.members}` : "—";
  $("sum-unread").textContent = summary.unread;
}

async function openStudent() {
  show("screen-student");
  $("parent-code").textContent = state.user.parent_code;
  loadSummary().catch(() => {});
  const { groups } = await api("GET", "/api/groups");
  const ul = $("student-groups");
  ul.replaceChildren();
  groups.forEach((g) => {
    const li = el("li", g.name, "clickable");
    li.addEventListener("click", guard(() => selectStudentGroup(g)));
    ul.appendChild(li);
  });
  const target = groups.find((g) => state.group && g.id === state.group.id) || groups[0];
  if (target) await selectStudentGroup(target);
}

async function selectStudentGroup(g) {
  state.group = g;
  document.querySelectorAll("#student-groups li").forEach((li) => li.classList.toggle("active", li.textContent === g.name));
  $("student-empty").classList.add("hidden");
  $("student-group").classList.remove("hidden");
  const { tasks } = await api("GET", `/api/groups/${g.id}/tasks`);
  const ul = $("student-tasks");
  ul.replaceChildren();
  if (!tasks.length) ul.appendChild(el("li", "Hozircha masala yo'q", "muted"));
  const now = new Date();
  tasks.forEach((t) => {
    const li = el("li", null, "clickable");
    const left = el("div");
    left.appendChild(el("div", t.title));
    left.appendChild(el("div", `Qiyinlik: ${"★".repeat(t.difficulty)} · Muddat: ${fmt(t.deadline)}`, "muted"));
    li.appendChild(left);
    const st = t.status;
    let pill;
    if (st.solved) pill = el("span", `Yechildi · ${st.score} ball`, "pill solved");
    else if (st.attempts_left === 0) pill = el("span", "Urinish tugadi", "pill failed");
    else if (new Date(t.deadline) < now) pill = el("span", "Muddat o'tdi", "pill late");
    else pill = el("span", `${st.attempts_left} urinish qoldi`, "pill");
    li.appendChild(pill);
    li.addEventListener("click", guard(() => openTask(t.id)));
    ul.appendChild(li);
  });
  await loadLeader("student-leader");
}

async function openTask(id) {
  const { task } = await api("GET", `/api/tasks/${id}`);
  state.task = task; state.from = null;
  show("screen-solve");
  $("solve-title").textContent = task.title;
  $("solve-meta").textContent = `Qiyinlik: ${"★".repeat(task.difficulty)} · Muddat: ${fmt(task.deadline)}`;
  $("solve-turn").textContent = task.fen.split(" ")[1] === "b" ? "Qora yuradi" : "Oq yuradi";
  renderBoard($("solve-board"), task.fen, true);
  $("solve-move").value = "";
  updateSolveStatus(task.status, task.answers);
}

function updateSolveStatus(st, answers) {
  const res = $("solve-result");
  const done = st.solved || st.attempts_left === 0;
  $("form-solve").querySelectorAll("input,button").forEach((x) => (x.disabled = done));
  $("solve-warning").classList.toggle("hidden", done || st.attempts_left !== 1);
  clearSelection();
  if (st.solved) { res.textContent = `✔ To'g'ri! Siz ${st.score} ball oldingiz.`; res.className = "result ok"; }
  else if (done) { res.textContent = `Urinishlar tugadi. To'g'ri javob: ${(answers || []).join(", ")}`; res.className = "result no"; }
  else { res.textContent = ""; res.className = "result"; }
  const moves = st.moves && st.moves.length ? " · Yurishlaringiz: " + st.moves.join(", ") : "";
  $("solve-attempts").textContent = `Urinishlar: ${st.attempts} / 3${moves}`;
}

// ---------- Ota-ona ----------
async function openParent() {
  show("screen-parent");
  const { children } = await api("GET", "/api/parent/children");
  const box = $("children");
  box.replaceChildren();
  if (!children.length) box.appendChild(el("div", "Farzandingizning profilidagi 8 belgili kodni kiriting.", "card"));
  children.forEach((c) => {
    const card = el("div", null, "card child");
    card.appendChild(el("h3", c.full_name));
    card.appendChild(el("p", "Guruhlar: " + (c.groups.join(", ") || "—"), "muted"));
    const a = c.attendance;
    card.appendChild(el("p", `Davomat: ${a.present} / ${a.total} mashg'ulot`));
    const t = el("table", null, "table");
    const head = el("tr");
    ["Masala", "Yurish", "Natija", "Vaqt"].forEach((h) => head.appendChild(el("th", h)));
    t.appendChild(head);
    c.recent.forEach((r) => {
      const tr = el("tr");
      tr.appendChild(el("td", r.title));
      tr.appendChild(el("td", r.move));
      tr.appendChild(el("td", r.correct ? `✔ +${r.score}` : "✘", r.correct ? "ok" : "no"));
      tr.appendChild(el("td", fmt(r.at)));
      t.appendChild(tr);
    });
    if (!c.recent.length) { const tr = el("tr"); const td = el("td", "Hali urinish yo'q", "muted"); td.colSpan = 4; tr.appendChild(td); t.appendChild(tr); }
    card.appendChild(t);
    box.appendChild(card);
  });
}

// ---------- Bildirishnomalar ----------
async function refreshBell() {
  if (!state.token) return;
  const { items } = await api("GET", "/api/notifications");
  const unread = items.filter((n) => !n.is_read).length;
  $("bell-count").textContent = unread;
  $("bell-count").classList.toggle("hidden", unread === 0);
  const ul = $("notes-list");
  ul.replaceChildren();
  if (!items.length) ul.appendChild(el("li", "Bildirishnoma yo'q", "muted"));
  items.forEach((n) => {
    const li = el("li", null, n.is_read ? "" : "unread");
    li.appendChild(el("div", n.text));
    li.appendChild(el("div", n.created_at, "muted"));
    ul.appendChild(li);
  });
}

// ---------- Hodisalarni ulash ----------
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".tab").forEach((tab) => tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t === tab));
    $("form-login").classList.toggle("hidden", tab.dataset.tab !== "login");
    $("form-register").classList.toggle("hidden", tab.dataset.tab !== "register");
  }));

  $("form-login").addEventListener("submit", guard(async (ev) => {
    const data = await api("POST", "/api/login", formData(ev.target));
    state.token = data.token;
    sessionStorage.setItem("token", data.token);
    ev.target.reset();
    await afterLogin();
  }));

  $("form-register").addEventListener("submit", guard(async (ev) => {
    const body = formData(ev.target);
    await api("POST", "/api/register", body);
    const data = await api("POST", "/api/login", { username: body.username, password: body.password });
    state.token = data.token;
    sessionStorage.setItem("token", data.token);
    ev.target.reset();
    toast("Xush kelibsiz!");
    await afterLogin();
  }));

  $("logout").addEventListener("click", guard(async () => {
    await api("POST", "/api/logout").catch(() => {});
    logoutLocal();
  }));

  $("form-group").addEventListener("submit", guard(async (ev) => {
    const { group } = await api("POST", "/api/groups", formData(ev.target));
    ev.target.reset();
    toast(`Guruh yaratildi. Kod: ${group.join_code}`);
    await openCoach(group.id);
  }));

  $("task-fen").addEventListener("input", previewFen);
  const tomorrow = new Date(Date.now() + 2 * 86400000 - new Date().getTimezoneOffset() * 60000);
  document.querySelector("#form-task [name=deadline]").value = tomorrow.toISOString().slice(0, 11) + "20:00";
  $("att-day").value = new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  $("att-day").addEventListener("change", guard(loadProgress));
  previewFen();

  $("form-task").addEventListener("submit", guard(async (ev) => {
    await api("POST", `/api/groups/${state.group.id}/tasks`, formData(ev.target));
    toast("Masala yuborildi — o'quvchilarga bildirishnoma ketdi");
    await loadProgress();
  }));

  $("form-join").addEventListener("submit", guard(async (ev) => {
    const { group } = await api("POST", "/api/groups/join", formData(ev.target));
    ev.target.reset();
    state.group = group;
    toast(`«${group.name}» guruhiga qo'shildingiz`);
    await openStudent();
  }));

  $("form-solve").addEventListener("submit", guard(async (ev) => {
    const move = $("solve-move").value.trim();
    if (!move) { toast("Avval yurishni tanlang yoki yozing", true); return; }
    const btn = $("solve-submit");
    btn.disabled = true; btn.textContent = "Tekshirilmoqda…";   // Nilsen 1: tizim holati ko'rinadi
    let r;
    try { r = await api("POST", `/api/tasks/${state.task.id}/submit`, { move }); }
    finally { btn.disabled = false; btn.textContent = "Tekshirish"; }
    const { task } = await api("GET", `/api/tasks/${state.task.id}`);
    updateSolveStatus(task.status, task.answers);
    if (!r.correct && r.attempts_left > 0) {
      $("solve-result").textContent = `✘ «${move}» — noto'g'ri. Yana ${r.attempts_left} ta urinish qoldi.`;
      $("solve-result").className = "result no";
    }
    $("solve-move").value = "";
  }));

  $("solve-back").addEventListener("click", guard(async () => { await openStudent(); }));
  $("solve-cancel").addEventListener("click", () => { clearSelection(); $("solve-move").value = ""; });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !$("screen-solve").classList.contains("hidden")) {
      clearSelection(); $("solve-move").value = "";
    }
  });

  // Eksport (Factory Method serverda): fayl token bilan olinadi va yuklab beriladi
  document.querySelectorAll("[data-export]").forEach((b) => b.addEventListener("click", guard(async () => {
    const fmt = b.dataset.export;
    const res = await fetch(`/api/groups/${state.group.id}/export.${fmt}`,
      { headers: { Authorization: "Bearer " + state.token } });
    if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || "Eksport xatosi");
    const url = URL.createObjectURL(await res.blob());
    const a = el("a"); a.href = url; a.download = `${state.group.name}.${fmt}`;
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    toast(`Jadval ${fmt.toUpperCase()} ko'rinishida yuklab olindi`);
  })));

  $("form-link").addEventListener("submit", guard(async (ev) => {
    const { child } = await api("POST", "/api/parent/link", formData(ev.target));
    ev.target.reset();
    toast(`${child.full_name} bog'landi`);
    await openParent();
  }));

  $("bell").addEventListener("click", guard(async () => {
    const box = $("notes");
    box.classList.toggle("hidden");
    if (!box.classList.contains("hidden")) {
      await refreshBell();
      await api("POST", "/api/notifications/read");
      $("bell-count").classList.add("hidden");
    }
  }));
  $("notes-close").addEventListener("click", () => $("notes").classList.add("hidden"));

  setInterval(() => refreshBell().catch(() => {}), 20000);
  if (state.token) afterLogin().catch(() => logoutLocal());
  else show("screen-auth");
});
