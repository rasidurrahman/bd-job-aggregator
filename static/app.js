const $ = id => document.getElementById(id);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const FIELDS = {source:"Source",priority:"Priority",match_score:"Score",match_reason:"Why it matched",Jobid:"Job ID",jobTitle:"Job title",companyName:"Company",location:"Location",WorkPlace:"Workplace",JobType:"Job type",jobNature:"Job nature",jobLevel:"Job level",experience:"Experience",eduRec:"Education",Salary:"Salary",Vacancies:"Vacancies",publishDate:"Published",deadline:"Deadline",AdType:"Ad type",listing_type:"Listing",location_category:"Location category",job_url:"Job URL"};
const FILTERS = ["priority","source","location_category","WorkPlace","JobType","jobNature","jobLevel","listing_type"];
const read = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) ?? d; } catch { return d; } };
const write = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { toast("Could not save in this browser"); } };

let jobs = [], shown = [], tab = "all", current = 0, limit = 60, loading = false;
let saved = read("savedJobs", {});

const key = j => j.job_url || [j.source, j.Jobid, j.jobTitle, j.companyName].join("|");
const link = j => /^https?:\/\//i.test(j.job_url) ? j.job_url : "";
const tabs = {all: () => true, high: j => j.priority === "High", new: j => j._is_new, saved: j => saved[key(j)]};
const pool = name => name === "saved" ? Object.values(saved) : jobs.filter(tabs[name]);

function due(j) {
  const t = Date.parse(j.deadline);
  if (isNaN(t)) return {text: j.deadline || "No deadline", time: Infinity};
  const days = Math.round((new Date(t).setHours(0,0,0,0) - new Date().setHours(0,0,0,0)) / 864e5);
  const text = days < 0 ? "Closed" : days === 0 ? "Closes today" : `${days} day${days > 1 ? "s" : ""} left`;
  return {text, hot: days >= 0 && days <= 5, time: days < 0 ? 1e15 + t : t};
}

function toast(message) {
  $("toast").textContent = message;
  $("toast").className = "show";
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => $("toast").className = "", 2200);
}

function compare(a, b) {
  const s = $("sort").value;
  if (s === "match_score") return b[s] - a[s];
  if (s === "deadline") return due(a).time - due(b).time || 0;
  if (s === "publishDate") return (Date.parse(b[s]) || 0) - (Date.parse(a[s]) || 0);
  return String(a[s]).localeCompare(b[s]);
}

function render(reset = true) {
  if (reset) { current = 0; limit = 60; $("list").scrollTop = 0; }
  const q = $("q").value.trim().toLowerCase();
  const picks = [...$("filters").querySelectorAll("select")];
  shown = pool(tab).filter(j =>
    (!q || Object.values(j).join(" ").toLowerCase().includes(q)) &&
    picks.every(s => !s.value || j[s.name] === s.value)).sort(compare);
  current = Math.max(0, Math.min(current, shown.length - 1));
  for (const b of $("tabs").children) {
    b.setAttribute("aria-pressed", b.dataset.tab === tab);
    b.querySelector("b").textContent = pool(b.dataset.tab).length;
  }
  if (loading) return;
  const empty = tab === "saved" ? "Press S on a job to keep it here." : jobs.length ? "No matches. Press X to clear filters." : "Enter a keyword and fetch jobs.";
  $("list").innerHTML = shown.slice(0, limit).map((j, i) => {
    const d = due(j);
    return `<li><button class="job" data-i="${i}">
      <span class="score" style="--s:${Number(j.match_score) || 0}">${esc(j.match_score)}</span>
      <span><strong>${esc(j.jobTitle)}</strong><small>${esc(j.companyName)}</small><small>${esc(j.location)}</small></span>
      <span class="due ${d.hot ? "hot" : ""}">${esc(d.text)}<small>${saved[key(j)] ? "★ Saved" : j._is_new ? "New" : ""}</small></span>
    </button></li>`;
  }).join("") + (shown.length > limit ? `<li><button id="more">Show more</button></li>` : "") || `<li class="empty">${empty}</li>`;
  $("summary").textContent = `${shown.length} shown, ${jobs.length} fetched`;
  select(current);
}

function select(i) {
  current = Math.max(0, Math.min(i, shown.length - 1));
  if (current >= limit) { limit += 60; return render(false); }
  $("list").querySelectorAll("[data-i]").forEach(el => el.classList.toggle("on", +el.dataset.i === current));
  $("list").querySelector(".on")?.scrollIntoView({block: "nearest"});
  const j = shown[current], box = $("detail");
  if (!j) { box.innerHTML = "<p>Select a job to see its details.</p>"; box.classList.remove("open"); return; }
  const rows = Object.entries(FIELDS)
    .filter(([k]) => j[k] && !["jobTitle","companyName","job_url"].includes(k))
    .map(([k, name]) => `<dt>${name}</dt><dd>${esc(j[k])}</dd>`).join("");
  box.innerHTML = `<div><button id="back">Close</button>
    <h2>${esc(j.jobTitle)}</h2><div lang="bn">${esc(j.job_title_bn)}</div>
    <p>${esc(j.companyName)}${j.also_on ? `<br>Also on ${esc(j.also_on)}` : ""}</p>
    <div class="actions">${link(j) ? `<a class="main" href="${esc(link(j))}" target="_blank" rel="noopener">Open posting</a>` : ""}
    <button id="save">${saved[key(j)] ? "★ Saved" : "☆ Save"} <kbd>S</kbd></button></div>
    <dl>${rows}</dl></div>`;
  box.classList.remove("in"); void box.offsetWidth; box.classList.add("in");
}

function toggleSave() {
  const j = shown[current];
  if (!j) return;
  const k = key(j), had = saved[k];
  had ? delete saved[k] : saved[k] = j;
  write("savedJobs", saved);
  toast(had ? "Removed from Saved" : "Saved");
  const open = $("detail").classList.contains("open");
  render(false);
  $("detail").classList.toggle("open", open && !!shown.length);
}

function buildFilters() {
  $("filters").innerHTML = FILTERS.map(k => {
    const options = [...new Set(jobs.map(j => j[k]).filter(Boolean))].sort();
    return `<select name="${k}" aria-label="${FIELDS[k]}"><option value="">${FIELDS[k]}: all</option>${options.map(v => `<option value="${esc(v)}">${esc(v)}</option>`).join("")}</select>`;
  }).join("");
}

async function post(url, body) {
  const res = await fetch(url, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (!res.ok) throw Error((await res.json().catch(() => ({}))).error || `Request failed (${res.status})`);
  return res;
}

async function runSearch(event) {
  event.preventDefault();
  if (loading) return;
  loading = true; $("run").disabled = true; $("run").textContent = "Fetching…";
  $("notice").hidden = true; $("keyword").blur();
  $("list").innerHTML = '<li class="load"></li>'.repeat(6);
  try {
    const data = await (await post("/api/search", {keyword: $("keyword").value})).json();
    jobs = data.jobs; tab = "all"; $("q").value = ""; buildFilters();
    $("notice").textContent = data.errors.join(". ");
    $("notice").hidden = !data.errors.length;
    toast(data.first_run ? `${jobs.length} jobs fetched` : `${jobs.length} jobs, ${data.new_count} new`);
  } catch (error) {
    $("notice").textContent = `Fetch failed: ${error.message}. Check that app.py is running.`;
    $("notice").hidden = false;
  }
  loading = false; $("run").disabled = false; $("run").textContent = "Fetch jobs";
  render();
}

function download(name, blob) {
  const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: name});
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

function exportCSV() {
  const cell = v => `"${String(v ?? "").replace(/^[=+\-@]/, "'$&").replace(/"/g, '""')}"`;
  const lines = [Object.values(FIELDS), ...shown.map(j => Object.keys(FIELDS).map(k => j[k]))];
  download("filtered_job_results.csv", new Blob(["\ufeff" + lines.map(l => l.map(cell).join(",")).join("\r\n")], {type: "text/csv"}));
}

async function exportExcel() {
  try { download("filtered_job_results.xlsx", await (await post("/api/export.xlsx", {jobs: shown})).blob()); }
  catch (error) { toast(error.message); }
}

function clearFilters() {
  $("q").value = "";
  $("filters").querySelectorAll("select").forEach(s => s.value = "");
  render();
}
const setTab = name => { tab = name; render(); };
function setTheme(name) {
  document.documentElement.dataset.theme = name;
  $("theme").textContent = name === "dracula" ? "Dracula" : "Mocha";
}
function toggleTheme() {
  const next = document.documentElement.dataset.theme === "dracula" ? "mocha" : "dracula";
  setTheme(next);
  write("theme", next);
}

$("fetch").onsubmit = runSearch;
$("q").oninput = $("sort").onchange = $("filters").onchange = () => render();
$("tabs").onclick = e => { const b = e.target.closest("button"); if (b) setTab(b.dataset.tab); };
$("list").onclick = e => {
  if (e.target.id === "more") { limit += 60; return render(false); }
  const row = e.target.closest("[data-i]");
  if (row) { select(+row.dataset.i); $("detail").classList.add("open"); }
};
$("detail").onclick = e => {
  if (e.target.closest("#save")) toggleSave();
  if (e.target.id === "back") $("detail").classList.remove("open");
};
Object.entries({reset: clearFilters, csv: exportCSV, xlsx: exportExcel, theme: toggleTheme, helpBtn: () => $("help").showModal()})
  .forEach(([id, fn]) => $(id).onclick = fn);

document.addEventListener("click", e => {
  if (!e.target.closest("details")) document.querySelector("details").open = false;
});

document.addEventListener("keydown", e => {
  if (e.ctrlKey || e.metaKey || e.altKey || $("help").open) return;
  if (e.key === "Escape") { document.activeElement.blur(); $("detail").classList.remove("open"); document.querySelector("details").open = false; return; }
  if (e.target.matches("input, select")) return;
  if (e.key === "Enter") {
    if (e.target.closest("button:not(.job), a, summary")) return;
    e.preventDefault();
    if (shown[current] && link(shown[current])) window.open(link(shown[current]), "_blank", "noopener");
    return;
  }
  const actions = {
    j: () => select(current + 1), ArrowDown: () => select(current + 1),
    k: () => select(current - 1), ArrowUp: () => select(current - 1),
    s: toggleSave, x: clearFilters, t: toggleTheme, e: exportCSV, E: exportExcel,
    "/": () => $("q").focus(), f: () => $("keyword").select(), "?": () => $("help").showModal(),
    1: () => setTab("all"), 2: () => setTab("high"), 3: () => setTab("new"), 4: () => setTab("saved")
  };
  const action = actions[e.key];
  if (action) { e.preventDefault(); action(); }
});

setTheme(read("theme", "mocha") === "dracula" ? "dracula" : "mocha");
[...$("tabs").children].forEach(b => b.append(document.createElement("b")));
render();