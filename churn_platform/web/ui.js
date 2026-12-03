"use strict";
// Shared helpers and building blocks. All text is added as text nodes, never HTML.

const view = document.getElementById("view");
const tip = document.getElementById("tip");
const state = { overview: null, assets: {}, cleanup: [] };

function build(element, attrs, children) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (value !== null && value !== undefined && value !== false) element.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child !== null && child !== undefined && child !== false) element.append(child);
  }
  return element;
}
const h = (tag, attrs, ...children) => build(document.createElement(tag), attrs, children);
const s = (tag, attrs, ...children) => build(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, children);

// A static export has no server, so answers come from files under /data.
const STATIC_SITE = document.documentElement.hasAttribute("data-static");

async function fetchJson(url, path) {
  const response = await fetch(url);
  if (response.status === 404 && STATIC_SITE) throw new Error("This item is not included in the online demo.");
  if (!response.ok) throw new Error(`Request failed (${response.status}) for ${path}`);
  return response.json();
}

async function api(path) {
  if (!STATIC_SITE) return fetchJson(path, path);
  const [route, query] = path.replace("/api/", "").split("?");
  const file = decodeURIComponent(route).replace(/[^A-Za-z0-9_/-]/g, "_"); // same rule as export.py
  const data = await fetchJson(`/data/${file}.json`, path);
  return route === "customers" ? filterCustomers(data, new URLSearchParams(query)) : data;
}

// Mirrors the server's customer filters.
function filterCustomers(data, query) {
  const reason = query.get("reason"), action = query.get("action"), search = (query.get("search") || "").toLowerCase();
  const found = data.customers.filter((c) => (!reason || c.reason_groups.includes(reason))
    && (!action || c.recommended_action === action) && (!search || c.user_id.includes(search)));
  return { total: found.length, customers: found.slice(0, 60) };
}

const pct = (v, digits = 1) => (v === null || v === undefined ? "–" : (100 * v).toFixed(digits) + "%");
const num = (v, digits = 3) => (v === null || v === undefined ? "–" : v.toFixed(digits));
const whole = (v) => Number(v).toLocaleString("en-IN");
const rupees = (v) => (v === null || v === undefined ? "–" : "₹" + Math.round(v).toLocaleString("en-IN"));
function bigRupees(v) {
  const size = Math.abs(v);
  if (size >= 1e7) return `₹${(v / 1e7).toFixed(2)} crore`;
  if (size >= 1e5) return `₹${(v / 1e5).toFixed(2)} lakh`;
  return rupees(v);
}
const words = (v) => String(v).replace(/_/g, " ");
const capital = (v) => v.charAt(0).toUpperCase() + v.slice(1);
const reasonLabel = (id) => state.overview.labels.reasons[id] || words(id);
const actionLabel = (id) => (id ? state.overview.labels.actions[id] || words(id) : "No action");
const planLabel = (id) => capital(words(id));
const armLabel = (arm) => ({ treatment: "Act", control: "Control group", global_holdout: "Holdout", not_targeted: "Not targeted" }[arm] || words(arm));
const daysBetween = (from, to) => Math.round((new Date(to) - new Date(from)) / 864e5);
const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ---------- blocks ----------
function pageHead(eyebrow, title, lead, ...extra) {
  return h("div", { class: "page-head" }, h("p", { class: "eyebrow" }, eyebrow), h("h1", {}, title),
    lead && h("p", { class: "lead" }, lead), extra);
}
function card(title, note, ...children) {
  return h("section", { class: "card" }, title && h("h2", {}, title), note && h("p", { class: "muted" }, note), children);
}
const row = (...children) => h("div", { class: "row" }, children);
function table(headers, rows) {
  return h("div", { class: "scroll" }, h("table", {},
    h("thead", {}, h("tr", {}, headers.map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((cells) => h("tr", {}, cells.map((x) =>
      h("td", { class: /^\d{4}-\d\d-\d\d$/.test(x) ? "nowrap" : null }, x)))))));
}
function tiles(items) {
  return h("div", { class: "tiles" }, items.map(([label, value, note]) => h("div", { class: "card tile" },
    h("span", {}, label), h("b", {}, String(value)), note && h("small", {}, note))));
}
function hover(element, text) {
  element.addEventListener("pointermove", (e) => {
    tip.hidden = false;
    tip.textContent = text;
    tip.style.left = Math.max(8, Math.min(e.clientX + 14, window.innerWidth - 290)) + "px";
    tip.style.top = e.clientY + 14 + "px";
  });
  element.addEventListener("pointerleave", () => { tip.hidden = true; });
  return element;
}
const accountLink = (id) => h("a", { href: `#customer/${id}` }, id);
const reasonTags = (ids) => (ids.length ? ids.map((r) => h("span", { class: "tag" }, reasonLabel(r))) : "–");
const armPill = (arm) => h("span", { class: `pill ${arm}` }, armLabel(arm));

/* Risk level: colour always comes with a word. */
function riskLevel(p) {
  if (p === null || p === undefined) return ["none", "Not scored"];
  if (p >= 0.45) return ["critical", "High"];
  if (p >= 0.3) return ["serious", "Raised"];
  if (p >= 0.2) return ["warning", "Watch"];
  return ["ok", "Low"];
}
function riskMeter(p) {
  const [level, name] = riskLevel(p);
  const fill = h("i", {});
  fill.style.width = `${100 * Math.min(1, p || 0)}%`;
  return h("span", { class: `meter ${level}` }, h("span", { class: "track" }, fill),
    h("span", {}, p === null || p === undefined ? name : `${pct(p, 0)} ${name}`));
}

// Simple original drawings, chosen by sport or genre. Paths use a 24 x 24 box.
const ICONS = {
  cricket: "M14 3l7 7-9 9-4-1-1-4zM7 17l-4 4M5 6a2.5 2.5 0 105 0 2.5 2.5 0 10-5 0",
  football: "M12 3a9 9 0 100 18 9 9 0 100-18M12 8l4 3-1.5 4.5h-5L8 11zM12 3v5M21 10l-5 1M17.5 19l-3-3.5M6.5 19l3-3.5M3 10l5 1",
  combat: "M8 3h8l5 5v8l-5 5H8l-5-5V8zM9 10h6v5H9zM9 10V8h6v2",
  golf: "M12 3v13M12 3l7 3-7 3M7 21c0-2.5 10-2.5 10 0M15 16.5a1.5 1.5 0 103 0 1.5 1.5 0 10-3 0",
  tennis: "M12 3a9 9 0 100 18 9 9 0 100-18M5 6c5 3 5 9 0 12M19 6c-5 3-5 9 0 12",
  comedy: "M12 3a9 9 0 100 18 9 9 0 100-18M8 14c2 3 6 3 8 0M9 9v1M15 9v1",
  drama: "M4 5h16v6a8 8 0 01-16 0zM8 10h2M14 10h2M9 16c2-2 4-2 6 0",
  thriller: "M10 3a7 7 0 100 14 7 7 0 100-14M15 15l6 6",
  action: "M13 2L4 14h6l-1 8 11-13h-7z",
  "game show": "M12 3l2.7 5.8 6.3.7-4.7 4.3 1.3 6.2L12 16.8 6.4 20l1.3-6.2L3 9.5l6.3-.7z",
  film: "M4 4h16v16H4zM8 4v16M16 4v16M4 9h4M4 15h4M16 9h4M16 15h4",
  data: "M4 6c0-4 16-4 16 0v12c0 4-16 4-16 0zM4 6c0 4 16 4 16 0M4 12c0 4 16 4 16 0",
  check: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6zM8.5 12l2.5 2.5 4.5-5",
  graph: "M6 8a2.5 2.5 0 100-5 2.5 2.5 0 000 5M18 10a2.5 2.5 0 100-5 2.5 2.5 0 000 5M10 21a2.5 2.5 0 100-5 2.5 2.5 0 000 5M8.5 6l7 1.5M7 8l2.5 8M16.5 10l-5 6.5",
  predict: "M3 20h18M4 16l5-6 4 3 7-9M15 4h5v5",
  act: "M4 12l16-8-6 16-3-6zM11 14l9-10",
  prove: "M5 21V10h3v11M11 21V4h3v17M17 21v-7h3v7",
};
const icon = (name) => s("svg", { class: "icon", viewBox: "0 0 24 24", "aria-hidden": "true" }, s("path", { d: ICONS[name] || ICONS.film }));

function artwork(item) {
  const key = item.id.split(":")[1];
  if (state.assets[key]) return h("img", { class: "art", src: `/assets/${state.assets[key]}`, alt: "" });
  return h("div", { class: `art drawn ${item.collection.toLowerCase().split(" ")[0]}`, "aria-hidden": "true" }, icon(item.theme));
}
