"use strict";

const view = document.getElementById("view");
const tip = document.getElementById("tip");
let overview;
let assets = {}; // optional images from the private brand_assets folder

// ---------- helpers ----------
function build(element, attrs, children) {
  for (const [key, value] of Object.entries(attrs || {})) {
    if (key.startsWith("on")) element.addEventListener(key.slice(2), value);
    else if (value !== null && value !== undefined) element.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child !== null && child !== undefined && child !== false) element.append(child);
  }
  return element;
}
const h = (tag, attrs, ...children) => build(document.createElement(tag), attrs, children);
const s = (tag, attrs, ...children) => build(document.createElementNS("http://www.w3.org/2000/svg", tag), attrs, children);
const pct = (v, digits = 1) => (v === null || v === undefined ? "–" : (100 * v).toFixed(digits) + "%");
const num = (v, digits = 3) => (v === null || v === undefined ? "–" : v.toFixed(digits));
const words = (v) => String(v).replace(/_/g, " ");
const reasonLabel = (id) => overview.labels.reasons[id] || words(id);
const actionLabel = (id) => (id ? overview.labels.actions[id] || words(id) : "No action");

async function api(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Request failed (${response.status}) for ${path}`);
  return response.json();
}

function card(title, note, ...children) {
  return h("section", { class: "card" }, h("h2", {}, title), note && h("p", { class: "muted" }, note), children);
}
function table(headers, rows) {
  return h("div", { class: "scroll" }, h("table", {},
    h("thead", {}, h("tr", {}, headers.map((x) => h("th", {}, x)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((x) => h("td", { class: /^\d{4}-\d\d-\d\d$/.test(x) ? "nowrap" : null }, x)))))));
}
function tiles(items) {
  return h("div", { class: "tiles" }, items.map(([label, value]) =>
    h("div", { class: "card tile" }, h("b", {}, String(value)), h("span", {}, label))));
}
function bars(items) {
  if (!items.length) return h("p", { class: "muted" }, "Nothing to show.");
  const max = Math.max(...items.map((i) => i[1]));
  return h("div", {}, items.map(([label, value]) => {
    const bar = h("div", { class: "bar" });
    bar.style.width = `${(100 * value) / max}%`;
    return h("div", { class: "bar-row" }, h("span", {}, label), h("div", {}, bar), h("span", {}, String(value)));
  }));
}
function hover(element, text) {
  const move = (e) => {
    tip.hidden = false;
    tip.textContent = text;
    tip.style.left = Math.min(e.clientX + 14, window.innerWidth - 290) + "px";
    tip.style.top = e.clientY + 14 + "px";
  };
  element.addEventListener("pointermove", move);
  element.addEventListener("pointerleave", () => { tip.hidden = true; });
  return element;
}

// ---------- charts ----------
function lossChart(months) {
  const width = 960, height = 220, left = 40, bottom = 24, top = 8;
  const max = Math.ceil(Math.max(...months.map((m) => m.voluntary + m.involuntary)) * 10) / 10 || 0.1;
  const y = (v) => height - bottom - (v / max) * (height - bottom - top);
  const step = (width - left) / months.length;
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Renewal loss rate by month" });
  for (let tick = 0; tick <= max + 1e-9; tick += max / 4) {
    svg.append(s("line", { class: "gridline", x1: left, x2: width, y1: y(tick), y2: y(tick) }),
      s("text", { x: 0, y: y(tick) + 4 }, pct(tick, 0)));
  }
  months.forEach((m, i) => {
    const x = left + i * step + step * 0.2, w = step * 0.6;
    const total = m.voluntary + m.involuntary;
    const upper = Math.max(0, y(m.voluntary) - y(total) - 2);
    svg.append(
      s("rect", { class: "s1", x, y: y(m.voluntary), width: w, height: y(0) - y(m.voluntary) }),
      s("rect", { class: "s2", x, y: y(total), width: w, height: upper, rx: 2 }));
    if (i % 3 === 0) svg.append(s("text", { x: x + w / 2, y: height - 6, "text-anchor": "middle" }, m.name));
    svg.append(hover(s("rect", { class: "hit", x: left + i * step, y: top, width: step, height: height - bottom }),
      `${m.name}\nVoluntary ${pct(m.voluntary)}\nInvoluntary ${pct(m.involuntary)}\n${m.due} periods due`));
  });
  return h("div", {},
    h("div", { class: "legend" }, h("span", {}, h("i", { class: "key k1" }), "Voluntary"),
      h("span", {}, h("i", { class: "key k2" }), "Involuntary (failed payment)")),
    h("div", { class: "scroll" }, svg),
    h("details", {}, h("summary", {}, "Table view"),
      table(["Snapshot month", "Periods due", "Voluntary", "Involuntary"],
        months.map((m) => [m.name, m.due, pct(m.voluntary), pct(m.involuntary)]))));
}

function effectChart(results) {
  const width = 760, rowHeight = 34, left = 160, right = 20;
  const limit = Math.max(0.05, ...results.map((r) => Math.max(Math.abs(r.low), Math.abs(r.high))));
  const x = (v) => left + ((v + limit) / (2 * limit)) * (width - left - right);
  const height = results.length * rowHeight + 28;
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Effect of treatment on loss rate" });
  svg.append(s("line", { class: "gridline", x1: x(0), x2: x(0), y1: 0, y2: height - 22 }),
    s("text", { x: x(0) - 4, y: height - 6 }, "0"),
    s("text", { x: left, y: height - 6 }, "◀ less loss"),
    s("text", { x: width - right - 66, y: height - 6 }, "more loss ▶"));
  results.forEach((r, i) => {
    const y = i * rowHeight + 18;
    const kind = r.verdict === "reduces loss" ? "good" : r.verdict === "increases loss" ? "harm" : "flat";
    svg.append(s("text", { x: 0, y: y + 4 }, words(r.segment)),
      s("line", { class: `ci ${kind}`, x1: x(r.low), x2: x(r.high), y1: y, y2: y }),
      s("circle", { class: kind, cx: x(r.difference), cy: y, r: 5 }),
      hover(s("rect", { class: "hit", x: 0, y: y - rowHeight / 2, width, height: rowHeight }),
        `${words(r.segment)}: ${r.verdict}\nDifference ${pct(r.difference)}\n95% interval ${pct(r.low)} to ${pct(r.high)}`));
  });
  return h("div", { class: "scroll" }, svg);
}

const COLUMNS = [
  ["Context", ["plan", "mandate", "billing", "cohort", "sport"]],
  ["Content", ["content"]], ["Account", ["account"]], ["Signals", ["signal"]],
  ["Reasons", ["reason"]], ["Actions", ["action"]], ["Constraints", ["constraint"]],
];

function wrap(text, size = 20) {
  const lines = [""];
  for (const word of text.split(" ")) {
    const last = lines[lines.length - 1];
    if (last && (last + " " + word).length > size) lines.push(word);
    else lines[lines.length - 1] = last ? `${last} ${word}` : word;
  }
  if (lines.length > 3) lines.splice(2, lines.length - 2, lines[2] + "…");
  return lines;
}

function graphChart(graph) {
  const colWidth = 160, boxWidth = 136, boxHeight = 48, gap = 12, head = 24;
  const columns = COLUMNS.map(([, types]) => graph.nodes.filter((n) => types.includes(n.type)));
  const tallest = Math.max(...columns.map((c) => c.length));
  const height = head + tallest * (boxHeight + gap);
  const width = COLUMNS.length * colWidth;
  const at = {};
  columns.forEach((nodes, c) => {
    const offset = head + ((tallest - nodes.length) * (boxHeight + gap)) / 2;
    nodes.forEach((n, i) => { at[n.id] = { x: c * colWidth + 12, y: offset + i * (boxHeight + gap), c }; });
  });
  const svg = s("svg", { class: "graph", viewBox: `0 0 ${width} ${height}`, role: "group", "aria-label": "Knowledge graph around this account" });
  COLUMNS.forEach(([title], c) => svg.append(s("text", { class: "heading", x: c * colWidth + 12, y: 14 }, title)));
  const edges = graph.edges.map((edge) => {
    const a = at[edge.source], b = at[edge.target];
    const forward = a.c <= b.c;
    const x1 = a.x + (forward ? boxWidth : 0), x2 = b.x + (forward ? 0 : boxWidth);
    const y1 = a.y + boxHeight / 2, y2 = b.y + boxHeight / 2, mid = (x1 + x2) / 2;
    const path = s("path", { class: "edge", d: `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}` });
    svg.append(path);
    return { edge, path };
  });
  const highlight = (id) => edges.forEach(({ edge, path }) => {
    const on = id && (edge.source === id || edge.target === id);
    path.setAttribute("class", `edge${on ? " on" : id ? " off" : ""}`);
  });
  for (const node of graph.nodes) {
    const p = at[node.id];
    const related = graph.edges.filter((e) => e.source === node.id || e.target === node.id)
      .map((e) => words(e.relation.toLowerCase()) + (e.props.detail ? ` (${e.props.detail})` : "")
        + (e.props.share ? ` (${pct(e.props.share, 0)} of viewing)` : ""));
    const open = () => { if (node.type === "content") location.hash = `#content/${node.id}`; };
    const lines = wrap(node.label);
    const group = s("g", {
      class: `node${node.id === graph.root ? " root" : ""}`, tabindex: 0,
      "aria-label": `${node.type} ${node.label}`, onclick: open,
      onkeydown: (e) => { if (e.key === "Enter") open(); },
      onpointerenter: () => highlight(node.id), onpointerleave: () => highlight(null),
      onfocus: () => highlight(node.id), onblur: () => highlight(null),
    },
      s("rect", { x: p.x, y: p.y, width: boxWidth, height: boxHeight, rx: 6 }),
      lines.map((line, i) => s("text", { x: p.x + 8, y: p.y + boxHeight / 2 + 4 + (i - (lines.length - 1) / 2) * 13 }, line)));
    hover(group, `${node.type}: ${node.label}\n${[...new Set(related)].slice(0, 6).join("\n")}`);
    svg.append(group);
  }
  const label = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));
  return h("div", {}, h("div", { class: "scroll" }, svg),
    h("details", {}, h("summary", {}, "Relationships as a table"),
      table(["From", "Relationship", "To"],
        graph.edges.map((e) => [label[e.source], words(e.relation.toLowerCase()), label[e.target]]))));
}

// ---------- pages ----------
// Simple original drawings, chosen by sport or genre. Paths use a 24 x 24 box.
const ICONS = {
  cricket: "M14 3l7 7-9 9-4-1-1-4zM7 17l-4 4M5 6a2.5 2.5 0 105 0 2.5 2.5 0 10-5 0",
  football: "M12 3a9 9 0 100 18 9 9 0 100-18M12 8l4 3-1.5 4.5h-5L8 11zM12 3v5M21 10l-5 1M17.5 19l-3-3.5M6.5 19l3-3.5M3 10l5 1",
  combat: "M8 3h8l5 5v8l-5 5H8l-5-5V8zM9 10h6v5H9zM9 10V8h6v2",
  tennis: "M12 3a9 9 0 100 18 9 9 0 100-18M5 6c5 3 5 9 0 12M19 6c-5 3-5 9 0 12",
  comedy: "M12 3a9 9 0 100 18 9 9 0 100-18M8 14c2 3 6 3 8 0M9 9v1M15 9v1",
  drama: "M4 5h16v6a8 8 0 01-16 0zM8 10h2M14 10h2M9 16c2-2 4-2 6 0",
  thriller: "M10 3a7 7 0 100 14 7 7 0 100-14M15 15l6 6",
  action: "M13 2L4 14h6l-1 8 11-13h-7z",
  "game show": "M12 3l2.7 5.8 6.3.7-4.7 4.3 1.3 6.2L12 16.8 6.4 20l1.3-6.2L3 9.5l6.3-.7z",
};
const FILM_ICON = "M4 4h16v16H4zM8 4v16M16 4v16M4 9h4M4 15h4M16 9h4M16 15h4";

function artwork(item) {
  const key = item.id.split(":")[1];
  if (assets[key]) return h("img", { class: "art", src: `/assets/${assets[key]}`, alt: "" });
  return h("div", { class: `art drawn ${item.collection.toLowerCase().split(" ")[0]}`, "aria-hidden": "true" },
    s("svg", { viewBox: "0 0 24 24" }, s("path", { d: ICONS[item.theme] || FILM_ICON })));
}

const badge = (featured) => h("span", { class: featured ? "badge" : "badge plain" }, featured ? "Featured" : "Invented");
const COLLECTIONS = ["Sports", "Originals", "TV shows", "New releases", "Regional"];

function rails(items, selected) {
  return COLLECTIONS.map((name) => {
    const members = items.filter((i) => i.collection === name);
    return members.length > 0 && card(name, null, h("div", { class: "rail" }, members.map((i) =>
      h("a", { class: "poster", href: `#content/${i.id}`, "aria-current": i.id === selected ? "true" : null },
        artwork(i), badge(i.featured), h("strong", {}, i.title),
        h("span", {}, `${i.followers} followers`, h("br"), i.on_air ? `On air to ${i.ends}` : `Starts ${i.starts}`)))));
  });
}

async function hero() {
  const items = await api("/api/content");
  const live = items.filter((i) => i.featured && i.on_air && i.kind === "tournament" && i.followers > 0)
    .sort((a, b) => a.ends.localeCompare(b.ends));
  if (!live.length) return null;
  const next = live[0];
  const impact = await api(`/api/exposure/${encodeURIComponent(next.id)}`);
  return h("section", { class: "hero" },
    artwork(next),
    h("span", { class: "eyebrow" }, `Ending soonest · ${next.ends} (assumed date)`),
    h("h2", {}, next.title),
    h("p", { class: "muted" }, `${impact.accounts} followers · ${impact.high_risk} flagged at risk · ${impact.no_alternative} with no next title found`),
    h("a", { class: "button", href: `#content/${next.id}` }, "See who is affected ›"));
}

const accountLink = (id) => h("a", { href: `#account/${id}` }, id);
const reasonTags = (ids) => (ids.length ? ids.map((r) => h("span", { class: "tag" }, reasonLabel(r))) : "–");

async function overviewPage() {
  const c = overview.counts, graph = overview.graph;
  return [
    await hero(),
    tiles([["Active subscribers", c.active], ["Risk-scored (direct, due in 30 days)", c.scored],
      ["Flagged at risk", c.flagged], ["Cancel pending", c.cancel_pending], ["Actions in treatment arm", c.to_execute]]),
    card("Renewal loss by snapshot month", "Share of periods due in the next 30 days that were lost.", lossChart(overview.losses.by_month)),
    h("div", { class: "row" },
      card("Why accounts are flagged", "One account can have several reasons.", bars(overview.reasons.map(([k, v]) => [reasonLabel(k), v]))),
      card("Recommended actions", "Includes control-arm accounts, who receive nothing.", bars(overview.actions.map(([k, v]) => [actionLabel(k), v])))),
    h("div", { class: "row" },
      card("Data quality gates", "Scoring stops if any gate fails.",
        table(["Gate", "Result", "Detail"], overview.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Fail", g.detail]))),
      card("19 November cohort", "Monthly subscribers who joined around the tour start and reach first renewal around 19 December.",
        tiles([["Accounts tagged", overview.cohort.accounts], ["In global holdout", overview.cohort.holdout]]))),
    h("div", { class: "row" },
      card("Knowledge graph: node types", null, bars(Object.entries(graph.node_types).sort((a, b) => b[1] - a[1]).map(([k, v]) => [words(k), v]))),
      card("Knowledge graph: relationships", null, bars(Object.entries(graph.relations).sort((a, b) => b[1] - a[1]).map(([k, v]) => [words(k.toLowerCase()), v])))),
  ];
}

async function accountsPage(params) {
  const query = new URLSearchParams(params);
  const data = await api(`/api/accounts?${query}`);
  const search = h("input", { name: "search", placeholder: "Account id", value: query.get("search") || "", "aria-label": "Account id" });
  const select = (name, label, options) => h("select", { name, "aria-label": label }, h("option", { value: "" }, label),
    options.map(([v, t]) => h("option", { value: v, selected: query.get(name) === v ? "" : null }, t)));
  const form = h("form", {
    onsubmit: (e) => {
      e.preventDefault();
      const next = new URLSearchParams([...new FormData(e.target)].filter(([, v]) => v));
      location.hash = `#accounts?${next}`;
    },
  }, search,
    select("reason", "All reasons", Object.entries(overview.labels.reasons).filter(([k]) => k !== "billing_context")),
    select("status", "All statuses", ["scored", "cancel_pending", "partner_billed", "not_due", "child_profile"].map((v) => [v, words(v)])),
    h("button", { type: "submit" }, "Filter"));
  return [card("Accounts", `${data.total} match. Showing the ${data.accounts.length} with the highest risk.`, form,
    table(["Account", "Status", "Period ends", "Voluntary risk", "Payment risk", "Reasons", "Recommended action", "Arm"],
      data.accounts.map((a) => [accountLink(a.user_id), words(a.status), a.period_end, pct(a.p_voluntary),
        pct(a.p_involuntary), reasonTags(a.reason_groups), actionLabel(a.recommended_action), words(a.experiment_arm)])))];
}

async function accountPage(id) {
  const { score, graph } = await api(`/api/account/${encodeURIComponent(id)}`);
  const verdict = score.execute ? "Would be carried out (nothing is sent from this platform)."
    : score.experiment_arm === "control" ? "Control arm: do not contact."
    : score.experiment_arm === "global_holdout" ? "Global holdout: never targeted."
    : "No action.";
  const label = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));
  const path = score.bridge && score.bridge.path.map((p) => (p.includes(":") ? label[p] || p.split(":")[1] : words(p.toLowerCase())));
  return [
    h("p", {}, h("a", { href: "#accounts" }, "← All accounts")),
    tiles([["Account", score.user_id], ["Voluntary risk", pct(score.p_voluntary)], ["Payment risk", pct(score.p_involuntary)],
      ["Period ends", score.period_end], ["Status", words(score.status)]]),
    h("div", { class: "row" },
      card("Decision", verdict,
        h("p", {}, h("b", {}, actionLabel(score.recommended_action))),
        table(["", ""], [["Reasons", reasonTags(score.reason_groups)], ["Arm", words(score.experiment_arm)],
          ["Blocked by", score.blocked_by.map((b) => overview.labels.constraints[b]).join("; ") || "–"],
          ["Plan", words(score.plan_id)], ["Billing", `${words(score.billing_owner)}, ${words(score.mandate_type)}`],
          ["Incremental value", "Not estimated until uplift is validated"]])),
      card("Content bridge", "A title still running after the followed ones end, found by walking the graph.",
        score.bridge ? [h("p", {}, h("b", {}, score.bridge.title), ` · ${score.bridge.starts} to ${score.bridge.ends}`),
          h("p", { class: "muted" }, path.join(" → "))] : h("p", { class: "muted" }, "No suitable title found."))),
    card("Knowledge graph", score.adult ? "Hover or tab to a node to trace its links. Select a content node to see who depends on it."
      : "Child profile: behavioural links are not stored.", graphChart(graph)),
    h("div", { class: "row" },
      card("Observed signals", "Facts about this account.",
        score.signals.length ? table(["Signal", "Detail"], score.signals.map((x) => [label[`signal:${x.id}`] || words(x.id), x.detail]))
          : h("p", { class: "muted" }, "No warning signals.")),
      card("Model drivers (voluntary risk)", "These explain the model's score. They do not show cause.",
        score.drivers.length ? table(["Feature", "Value", "Log-odds"],
          score.drivers.map((d) => [words(d.feature), d.value, (d.log_odds > 0 ? "+" : "") + num(d.log_odds, 2)]))
          : h("p", { class: "muted" }, "This account is not model-scored."))),
  ];
}

async function contentPage(id) {
  const items = await api("/api/content");
  const selected = id || items[0].id;
  const impact = await api(`/api/exposure/${encodeURIComponent(selected)}`);
  return [
    h("p", { class: "muted" }, "Select a title. Followers are accounts giving it at least 20% of recent viewing. Dates are assumptions."),
    rails(items, selected),
    h("div", { id: "impact" }),
    card(`If ${impact.title} ended or lost rights`, "What its followers would have left, based on current graph links.",
      tiles([["Followers", impact.accounts], ["Followers flagged at risk", impact.high_risk], ["No alternative found", impact.no_alternative]])),
    h("div", { class: "row" },
      card("Best alternative for followers", null, bars(impact.alternatives)),
      card("Highest-risk followers", "Only model-scored accounts are listed.",
        impact.top_accounts.length ? table(["Account", "Voluntary risk", "Share of viewing", "Alternative"],
          impact.top_accounts.map((a) => [accountLink(a.user_id), pct(a.p_voluntary), pct(a.share, 0), a.alternative || "None"]))
          : h("p", { class: "muted" }, "None."))),
    h("details", {}, h("summary", {}, "All titles as a table"),
      table(["Title", "Source", "Type", "Window", "Followers"], items.map((i) => [
        h("a", { href: `#content/${i.id}` }, i.title), i.featured ? "Featured" : "Invented",
        i.kind, `${i.starts} to ${i.ends}`, i.followers]))),
  ];
}

async function modelsPage() {
  const [report, experiments] = await Promise.all([api("/api/models"), api("/api/experiments")]);
  const blocks = Object.entries(report.targets).map(([target, result]) => card(
    `${target[0].toUpperCase() + target.slice(1)} loss model`,
    "M0 is a rules baseline, M1 is regularised logistic regression. Both are tested on later time windows.",
    table(["Window", "Model", "Rows", "Base rate", "PR-AUC", "ROC-AUC", "Top-decile lift", "Brier"],
      Object.entries(result.windows).flatMap(([name, w]) => ["M0", "M1"].map((m) => [name, m, w[m].rows, pct(w[m].base_rate),
        num(w[m].pr_auc), num(w[m].roc_auc), num(w[m].top_decile_lift, 2), num(w[m].brier)]))),
    h("h2", {}, "Calibration by billing segment"),
    table(["Window", "Segment", "Rows", "Predicted", "Actual"], Object.entries(result.windows).flatMap(([name, w]) =>
      w.segments.map((g) => [name, g.segment, g.rows, pct(g.predicted), pct(g.actual)]))),
    h("h2", {}, "Release gates"),
    table(["Gate", "Result"], result.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Not met"]))));
  const signed = (v) => (v > 0 ? "+" : "") + num(v);
  const comparison = card("Do graph features improve prediction?",
    `The same logistic model trained with and without ${report.graph_features.map(words).join(", ")}, tested on the same later periods. `
    + "A difference counts only if its 95% interval stays on one side of zero. This measures offline accuracy on synthetic data, not retained revenue.",
    table(["Loss type", "Window", "PR-AUC with graph", "PR-AUC without", "Difference", "95% interval", "Top-decile lift with / without", "Verdict"],
      Object.entries(report.targets).flatMap(([target, result]) => result.graph_comparison.map((c) => [
        target, c.window, num(c.with_graph), num(c.without_graph), signed(c.difference),
        `${signed(c.low)} to ${signed(c.high)}`, `${num(c.lift_with, 2)} / ${num(c.lift_without, 2)}`, c.verdict]))));
  return [
    comparison,
    card("Randomized content-bridge test (synthetic history)",
      "Treatment minus control loss rate, with 95% intervals. The effects were planted in the generator.",
      effectChart(experiments),
      table(["Segment", "Treatment", "Control", "Difference", "Verdict"], experiments.map((r) => [words(r.segment),
        `${pct(r.treatment_loss)} of ${r.treatment_n}`, `${pct(r.control_loss)} of ${r.control_n}`, pct(r.difference), r.verdict]))),
    blocks,
  ];
}

async function route() {
  const [path, params = ""] = location.hash.slice(1).split("?");
  const [page = "overview", id] = path.split("/");
  const section = page === "account" ? "accounts" : page || "overview";
  document.querySelectorAll("nav a").forEach((a) =>
    a.hash === `#${section}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  tip.hidden = true;
  try {
    const pages = {
      overview: overviewPage, accounts: () => accountsPage(params), account: () => accountPage(id),
      content: () => contentPage(id), models: modelsPage,
    };
    const content = await (pages[page] || overviewPage)();
    view.replaceChildren(...content.flat(Infinity).filter(Boolean));
    if (page === "content" && id) document.getElementById("impact")?.scrollIntoView();
    else window.scrollTo(0, 0);
  } catch (error) {
    view.replaceChildren(card("Could not load this page", error.message));
  }
}

function showLogo() {
  if (!assets.logo) return;
  const note = "Images come from files on this computer.";
  document.querySelector(".brand").replaceChildren(
    h("img", { src: `/assets/${assets.logo}`, alt: "Logo supplied on this computer", title: note }));
}

Promise.all([api("/api/overview"), api("/api/assets")]).then(([data, files]) => {
  overview = data;
  assets = files;
  showLogo();
  document.getElementById("run").textContent =
    `Data through ${data.run.data_through} · model ${data.run.versions.model} · policy ${data.run.versions.policy}`;
  window.addEventListener("hashchange", route);
  route();
}).catch((error) => view.replaceChildren(card("Could not load the platform", error.message)));
