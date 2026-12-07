const el = id => document.getElementById(id);
const form = el("task-form");
const auth = el("credentials");
const statuses = {pending: "К выполнению", in_progress: "В работе", completed: "Выполнено"};
const priorities = {low: "Низкий", medium: "Средний", high: "Высокий"};
let user, editing, timer, version = 0, offset = 0;
const limit = 20;
function localDate(d = new Date()) {
  return [d.getFullYear(), String(d.getMonth() + 1).padStart(2, "0"), String(d.getDate()).padStart(2, "0")].join("-");
}

let chosenDate = "";
let weekStart = monday(new Date());
let columns = false;
function monday(date) {
  const start = new Date(date.getFullYear(), date.getMonth(), date.getDate(), 12);
  start.setDate(start.getDate() - (start.getDay() + 6) % 7);
  return start;
}
function shifted(date, days) {
  const next = new Date(date);
  next.setDate(next.getDate() + days);
  return next;
}
function drawWeek() {
  const format = (day, options) => day.toLocaleDateString("ru-RU", options);
  const end = shifted(weekStart, 6);
  const label = {day:"numeric", month:"long"};
  el("week-title").textContent = format(weekStart, label) + " — " + format(end, {...label, year:"numeric"});
  el("week-days").replaceChildren();
  for (let i = 0; i < 7; i++) {
    const day = shifted(weekStart, i), iso = localDate(day);
    const button = node("button", "", "date-tab");
    button.dataset.date = iso;
    button.setAttribute("aria-label", format(day, {dateStyle:"full"}));
    button.setAttribute("aria-pressed", String(chosenDate === iso));
    if (iso === localDate()) button.setAttribute("aria-current", "date");
    button.append(node("small", format(day,{weekday:"short"})), node("b", day.getDate()));
    button.onclick = () => selectDate(iso);
    el("week-days").append(button);
  }
  el("scope").textContent = chosenDate ? format(new Date(chosenDate + "T12:00:00"), label) : "Все задачи";
  el("view-all").hidden = !chosenDate;
}
function selectDate(value) {
  chosenDate = value;
  offset = 0;
  drawWeek();
  refresh();
}
for (const [id, delta] of [["prev-week",-7],["next-week",7]]) {
  el(id).onclick = () => {
    weekStart = shifted(weekStart, delta);
    if (chosenDate) selectDate(localDate(shifted(new Date(chosenDate + "T12:00:00"), delta)));
    else drawWeek();
  };
}
el("view-today").onclick = () => {
  weekStart = monday(new Date());
  selectDate(localDate());
};
el("view-all").onclick = () => selectDate("");
function drawCalendar() {
  const d = new Date();
  el("stamp").dateTime = localDate(d);
  el("month-year").textContent = d.toLocaleDateString("ru-RU", {month:"long", year:"numeric"}).replace(" г.", "");
  el("day").textContent = String(d.getDate()).padStart(2, "0");
  el("weekday").textContent = d.toLocaleDateString("ru-RU", {weekday:"long"});
  const cells = "Пн Вт Ср Чт Пт Сб Вс".split(" ").map(w => node("small", w));
  const first = new Date(d.getFullYear(), d.getMonth(), 1);
  const length = new Date(d.getFullYear(), d.getMonth() + 1, 0).getDate();
  for (let i = 0; i < (first.getDay() + 6) % 7; i++) cells.push(node("span", ""));
  for (let n = 1; n <= length; n++) cells.push(node("span", n, n === d.getDate() ? "current" : ""));
  el("calendar").replaceChildren(...cells);
}
drawCalendar();
window.addEventListener("focus", () => {
  if (localDate() !== el("stamp").dateTime) {
    drawCalendar();
    drawWeek();
    if (user) refresh();
  }
});
for (const [options, inputs] of [[statuses, [form.elements.status, el("status-filter")]], [priorities, [form.elements.priority, el("priority-filter")]]]) {
  for (const input of inputs) for (const [key, label] of Object.entries(options)) input.add(new Option(label, key));
}

function message(text = "", box = el("notice")) {
  box.textContent = text;
  box.hidden = !text;
}

async function api(path, method = "GET", data) {
  const options = {method};
  if (data !== undefined) {
    options.headers = {"Content-Type": "application/json"};
    options.body = JSON.stringify(data);
  }
  const res = await fetch("/api" + path, options);
  if (res.status === 204) return;
  const body = await res.json();
  if (!res.ok) {
    if (res.status === 401 && user) showAuth("/login");
    const error = new Error(typeof body.detail === "string" ? body.detail : "Проверьте значения полей.");
    error.status = res.status;
    throw error;
  }
  return body;
}

function showAuth(path) {
  user = null;
  version++;
  if (el("editor").open) el("editor").close();
  el("board").hidden = el("account").hidden = el("stats").hidden = true;
  el("quick").reset();
  el("entry").hidden = false;
  el("auth").hidden = false;
  el("rows").replaceChildren();
  auth.reset();
  const register = path === "/register";
  el("auth-title").textContent = register ? "Создать аккаунт" : "Вход в Створ";
  el("auth-intro").textContent = register ? "Имя: 3–32 символа (a–z, 0–9, _). Пароль: от 8 символов." : "Войдите, чтобы открыть свои задачи.";
  el("sign").textContent = register ? "Зарегистрироваться" : "Войти";
  auth.elements.password.autocomplete = register ? "new-password" : "current-password";
  el("switch").href = register ? "/login" : "/register";
  el("switch").textContent = register ? "Уже есть аккаунт? Войти" : "Создать аккаунт";
  history.replaceState(null, "", register ? "/register" : "/login");
}

async function showBoard(profile) {
  user = profile;
  history.replaceState(null, "", "/");
  el("entry").hidden = true;
  el("auth").hidden = true;
  el("board").hidden = el("account").hidden = el("stats").hidden = false;
  el("username").textContent = profile.username;
  el("avatar").textContent = profile.username[0].toUpperCase();
  chosenDate = "";
  weekStart = monday(new Date());
  drawWeek();
  offset = 0;
  for (const id of ["search","status-filter","priority-filter"]) el(id).value = "";
  await refresh();
}

auth.onsubmit = async event => {
  event.preventDefault();
  el("sign").disabled = true;
  message();
  const data = Object.fromEntries(new FormData(auth));
  try {
    if (location.pathname === "/register") await api("/users/register", "POST", data);
    await api("/auth/login", "POST", data);
    auth.reset();
    await showBoard(await api("/users/me"));
  } catch (e) { message(e.message); }
  finally { el("sign").disabled = false; }
};
el("logout").onclick = async () => {
  try { await api("/auth/logout", "POST"); message(); showAuth("/login"); }
  catch (e) { message(e.message); }
};

function node(tag, text, cls) {
  const n = document.createElement(tag);
  n.textContent = text;
  if (cls) n.className = cls;
  return n;
}
function row(task) {
  const item = node("article", "", "row");
  const completed = task.status === "completed";
  item.classList.toggle("completed", completed);
  const check = document.createElement("input");
  check.type = "checkbox";
  check.checked = completed;
  check.setAttribute("aria-label", (completed ? "Вернуть в список: " : "Завершить: ") + task.title);
  check.onchange = async () => {
    check.disabled = true;
    try {
      await api("/tasks/" + task.id, "PATCH", {status: check.checked ? "completed" : "pending"});
      await refresh();
    } catch (e) { check.checked = completed; message(e.message); }
    finally { check.disabled = false; }
  };
  const info = node("div", "", "info");
  info.append(node("h2", task.title));
  if (task.description) info.append(node("p", task.description));
  const priority = node("span", priorities[task.priority], "priority " + task.priority);
  const date = node("time", task.due_date ? task.due_date.split("-").reverse().join(".") : "Без срока", "due");
  if (task.due_date) date.dateTime = task.due_date;
  const status = document.createElement("select");
  status.className = "status";
  status.setAttribute("aria-label", "Статус: " + task.title);
  for (const [value, label] of Object.entries(statuses)) status.add(new Option(label,value));
  status.value = task.status;
  status.onchange = async () => {
    status.disabled = true;
    try {
      await api("/tasks/" + task.id, "PATCH", {status:status.value});
      await refresh();
    } catch (e) { status.value = task.status; message(e.message); }
    finally { status.disabled = false; }
  };
  const edit = node("button", "Изменить"), remove = node("button", "Удалить");
  edit.onclick = () => openEditor(task);
  remove.onclick = async () => {
    if (!confirm("Удалить задачу «" + task.title + "»?")) return;
    remove.disabled = true;
    try { await api("/tasks/" + task.id, "DELETE"); await refresh(); }
    catch (e) { message(e.message); remove.disabled = false; }
  };
  const actions = node("div", "", "card-actions");
  const copy = node("button", "Дублировать");
  copy.onclick = () => openEditor(task, true);
  actions.append(edit, copy, remove);
  item.append(check, info, status, priority, date, actions);
  return item;
}

function renderBoard(tasks) {
  const board = el("rows");
  board.replaceChildren();
  if (!tasks.length) return;
  if (!columns) {
    board.replaceChildren(...tasks.map(row));
    return;
  }
  const lanes = new Map();
  for (const [status, title] of Object.entries(statuses)) {
    const lane = node("section", "", "lane " + status);
    lane.setAttribute("aria-label", title);
    lane.append(node("h3", title));
    board.append(lane);
    lanes.set(status, lane);
  }
  for (const task of tasks) lanes.get(task.status).append(row(task));
}

async function refresh(stats = true) {
  if (!user) return;
  const current = ++version;
  const query = new URLSearchParams({limit, offset});
  if (chosenDate) query.set("due_date", chosenDate);
  const search = el("search").value.trim();
  if (search) query.set("search", search);
  for (const name of ["status","priority"]) {
    const value = el(name + "-filter").value;
    if (value) query.set(name, value);
  }
  try {
    const counts = stats ? Promise.all(["","&status=in_progress","&status=completed"].map(q => api("/tasks?limit=1" + q))) : null;
    const [page, totals] = await Promise.all([api("/tasks?" + query), counts]);
    if (current !== version) return;
    if (totals) ["total","progress","done"].forEach((id, i) => el(id).textContent = totals[i].total);
    if (!page.items.length && offset > 0) {
      offset = Math.max(0, Math.floor((page.total - 1) / limit) * limit);
      return refresh(stats);
    }
    message();
    renderBoard(page.items);
    el("empty").hidden = page.items.length > 0;
    const filtered = query.has("search") || query.has("status") || query.has("priority");
    el("empty-title").textContent = filtered ? "Задачи не найдены" : chosenDate ? "На этот день задач нет" : "Список пока пуст";
    el("empty-text").textContent = filtered ? "Попробуйте изменить поиск или фильтры." : "Введите название в строке выше и нажмите Enter.";
    el("pages").hidden = page.total <= limit;
    el("page").textContent = (offset + 1) + "–" + Math.min(offset + limit, page.total) + " из " + page.total;
    el("prev").disabled = offset === 0;
    el("next").disabled = offset + limit >= page.total;
  } catch (e) { if (current === version) message(e.message); }
}

for (const id of ["ledger","kanban"]) el(id).onclick = () => {
  columns = id === "kanban";
  el("rows").classList.toggle("columns", columns);
  el("ledger").setAttribute("aria-pressed", String(!columns));
  el("kanban").setAttribute("aria-pressed", String(columns));
  refresh();
};

function showNewTask(date) {
  if (chosenDate !== date) chosenDate = "";
  drawWeek();
  offset = 0;
  for (const id of ["search","status-filter","priority-filter"]) el(id).value = "";
}
el("quick").onsubmit = async event => {
  event.preventDefault();
  const input = el("quick-title");
  const title = input.value.trim();
  if (!title) { message("Введите название задачи."); input.focus(); return; }
  if (input.disabled) return;
  const date = chosenDate || null;
  const submit = el("quick").querySelector("button");
  input.disabled = submit.disabled = true;
  try {
    await api("/tasks", "POST", {title, due_date:date});
    input.value = "";
    showNewTask(date);
    await refresh();
  } catch (e) { message(e.message); }
  finally { input.disabled = submit.disabled = false; input.focus(); }
};

el("search").oninput = () => {
  clearTimeout(timer);
  timer = setTimeout(() => { offset = 0; refresh(false); }, 180);
};
for (const id of ["status-filter","priority-filter"]) el(id).onchange = () => { offset = 0; refresh(false); };
el("prev").onclick = () => { offset -= limit; refresh(false); };
el("next").onclick = () => { offset += limit; refresh(false); };

function openEditor(task = null, copy = false) {
  editing = copy ? null : task;
  form.reset();
  for (const name of ["title","description","status","priority","due_date"]) {
    form.elements[name].value = task?.[name] ?? ({status:"pending", priority:"medium"}[name] || "");
  }
  el("dialog-title").textContent = task ? "Изменить задачу" : "Новая задача";
  if (!task) form.elements.due_date.value = chosenDate;
  if (copy) {
    form.elements.status.value = "pending";
    el("dialog-title").textContent = "Копия задачи";
  }
  message("", el("form-error"));
  el("editor").showModal();
  form.elements.title.focus();
}
el("create").onclick = () => openEditor();
el("cancel").onclick = () => el("editor").close();
form.onsubmit = async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(form));
  data.title = data.title.trim();
  if (!data.title) return message("Введите название задачи.", el("form-error"));
  data.description ||= null;
  data.due_date ||= null;
  el("save").disabled = true;
  try {
    await api(editing ? "/tasks/" + editing.id : "/tasks", editing ? "PATCH" : "POST", data);
    if (!editing) showNewTask(data.due_date);
    el("editor").close();
    await refresh();
  } catch (e) { message(e.message, el("editor").open ? el("form-error") : el("notice")); }
  finally { el("save").disabled = false; }
};

api("/users/me").then(showBoard).catch(e => {
  showAuth(location.pathname);
  if (e.status !== 401) message(e.message);
});
