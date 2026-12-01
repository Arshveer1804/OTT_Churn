"use strict";
// Predictive analytics: forecast, targeting, segments, drivers and the graph at work.

/* Three columns (signals, reasons, next steps) joined by ribbons sized by subscribers.
   Returns { element, trace(item or null) }. */
function flowChart(flow, names) {
  const width = 980, boxWidth = 210, gap = 8, head = 24, height = 460;
  const order = [new Map(), new Map(), new Map()];
  const add = (column, key, n) => order[column].set(key, (order[column].get(key) || 0) + n);
  flow.signal_reason.forEach(([a, , n]) => add(0, a, n));
  flow.reason_action.forEach(([a, b, n]) => { add(1, a, n); add(2, b, n); });
  const x = [0, (width - boxWidth) / 2, width - boxWidth];
  const boxes = order.map((column, c) => {
    const entries = [...column].sort((a, b) => b[1] - a[1]);
    const total = entries.reduce((n, e) => n + e[1], 0) || 1;
    const room = height - head - gap * (entries.length - 1) - 26 * entries.length;
    let top = head;
    return new Map(entries.map(([key, n]) => {
      const box = { x: x[c], y: top, h: 26 + Math.max(0, room) * (n / total), n };
      top += box.h + gap;
      return [key, box];
    }));
  });
  const svg = s("svg", { class: "flow", viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": "Signals lead to reasons, and reasons to next steps" });
  ["Signals observed", "Reasons", "Next step chosen"].forEach((title, c) => svg.append(s("text", { class: "heading", x: x[c], y: 14 }, title)));
  const ribbons = [];
  const thickest = Math.max(1, ...flow.signal_reason.map((l) => l[2]), ...flow.reason_action.map((l) => l[2]));
  const link = (column, from, to, n) => {
    const a = boxes[column].get(from), b = boxes[column + 1].get(to);
    if (!a || !b) return;
    const x1 = a.x + boxWidth, y1 = a.y + a.h / 2, y2 = b.y + b.h / 2, mid = (x1 + b.x) / 2;
    const path = s("path", { class: "ribbon", "stroke-width": 1.5 + (18 * n) / thickest, d: `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${b.x},${y2}` });
    hover(path, `${names[column](from)} → ${names[column + 1](to)}\n${n} subscribers`);
    svg.append(path);
    ribbons.push({ path, column, from, to });
  };
  flow.signal_reason.forEach((l) => link(0, ...l));
  flow.reason_action.forEach((l) => link(1, ...l));
  const nodes = [];
  boxes.forEach((column, c) => column.forEach((box, key) => {
    const lines = wrap(names[c](key), 30), room = box.h >= 40 ? 2 : 1;
    const text = lines.slice(0, room);
    if (lines.length > room) text[room - 1] += "…";
    const group = s("g", { class: "node" }, s("rect", { x: box.x, y: box.y, width: boxWidth, height: box.h, rx: 6 }),
      text.map((line, i) => s("text", { x: box.x + 8, y: box.y + box.h / 2 + 4 + (i - (text.length - 1) / 2) * 13 }, line)),
      s("text", { class: "total", x: box.x + boxWidth - 6, y: box.y + 12, "text-anchor": "end" }, String(box.n)));
    hover(group, `${names[c](key)}\n${box.n} subscriber links`);
    svg.append(group);
    nodes.push({ group, column: c, key });
  }));
  function trace(item) {
    const picked = item && [new Set(item.signals), new Set(item.reasons), new Set([item.action])];
    nodes.forEach((n) => n.group.setAttribute("class", `node${picked ? (picked[n.column].has(n.key) ? " on" : " off") : ""}`));
    ribbons.forEach((r) => r.path.setAttribute("class",
      `ribbon${picked ? (picked[r.column].has(r.from) && picked[r.column + 1].has(r.to) ? " on" : " off") : ""}`));
  }
  return { element: h("div", { class: "scroll" }, svg), trace };
}

/* Steps through the highest-value cases and lights their path in the flow. */
function reasoningReplay(data) {
  const signalName = (k) => data.signals[k] || words(k);
  const actionName = (k) => (k === "none" ? "No action" : actionLabel(k));
  const chart = flowChart(data.flow, [signalName, reasonLabel, actionName]);
  const detail = h("div", { class: "case" });
  const list = h("ul", { class: "feed" }, data.feed.map((item, i) => h("li", {},
    h("button", { type: "button", onclick: () => { stop(); show(i); } }, h("b", {}, item.user_id), h("span", {}, `${pct(item.p, 0)} · ${rupees(item.value_at_risk)}`)))));
  let at = 0, timer = null;
  const play = h("button", { type: "button", onclick: () => (timer ? stop() : start()) }, "▶ Play");
  const everyone = h("button", { type: "button", class: "ghost", onclick: () => { stop(); chart.trace(null); detail.replaceChildren(h("p", { class: "muted" }, "Showing all flagged subscribers.")); } }, "Show everyone");
  function show(i) {
    at = i;
    const item = data.feed[i];
    chart.trace(item);
    [...list.children].forEach((li, n) => li.classList.toggle("on", n === i));
    detail.replaceChildren(h("p", {}, accountLink(item.user_id), " ", armPill(item.arm)),
      h("p", {}, h("b", {}, item.signals.map(signalName).join(" + ") || "Model signal"), " → ", item.reasons.map(reasonLabel).join(", "), " → ", h("b", {}, actionName(item.action))));
  }
  function stop() { clearInterval(timer); timer = null; play.textContent = "▶ Play"; }
  function start() {
    play.textContent = "❚❚ Pause";
    timer = setInterval(() => show((at + 1) % data.feed.length), 3000);
  }
  state.cleanup.push(() => clearInterval(timer));
  if (data.feed.length) { show(0); if (!reducedMotion()) start(); }
  return h("div", {}, h("div", { class: "controls" }, play, everyone), detail, chart.element,
    h("p", { class: "muted" }, "Highest value at risk. Select a subscriber to trace their path."), list);
}

function targeting(points) {
  const total = points.reduce((n, p) => n + p[0], 0) || 1;
  const output = h("div", {});
  const slider = h("input", { type: "range", min: 10, max: 60, step: 5, value: 30, id: "threshold", oninput: () => update() });
  const label = h("label", { for: "threshold" });
  function update() {
    const cut = Number(slider.value) / 100, chosen = points.filter((p) => p[0] >= cut);
    const losses = chosen.reduce((n, p) => n + p[0], 0), value = chosen.reduce((n, p) => n + p[1], 0);
    label.textContent = `Include renewals with at least ${slider.value}% risk`;
    output.replaceChildren(tiles([["Subscribers included", count(chosen.length), pct(chosen.length / (points.length || 1), 0) + " of scored"],
      ["Expected losses among them", count(losses), `${pct(losses / total, 0)} of all expected losses`],
      ["Value at risk covered", bigRupees(value)], ["Expected to stay anyway", count(chosen.length - losses), "why a control group matters"]]));
  }
  update();
  return card("How many should we reach?", "A wider net finds more leavers and also more people who would have stayed. This does not show that contacting them changes the outcome.",
    h("div", { class: "slider" }, label, slider), output);
}

function heatmap(cells) {
  const plans = [...new Set(cells.map((c) => c.plan))], languages = [...new Set(cells.map((c) => c.language))];
  const cell = (plan, language) => {
    const found = cells.find((c) => c.plan === plan && c.language === language);
    if (!found || found.accounts < 10) return h("td", { class: "muted" }, found ? `few (${found.accounts})` : "–");
    const element = h("td", { class: "heat" }, h("b", {}, pct(found.risk, 0)), h("small", {}, `${found.accounts} renewals`));
    // Fixed 0–50% scale, so small differences are not exaggerated.
    element.style.background = `rgba(57, 135, 229, ${0.08 + 0.75 * Math.min(1, found.risk / 0.5)})`;
    return element;
  };
  return h("div", { class: "scroll" }, h("table", {}, h("thead", {}, h("tr", {}, h("th", {}, "Plan"), languages.map((l) => h("th", {}, l)))),
    h("tbody", {}, plans.map((p) => h("tr", {}, h("th", {}, planLabel(p)), languages.map((l) => cell(p, l)))))));
}

async function predictPage() {
  const [data, dashboard] = await Promise.all([api("/api/predict"), api("/api/dashboard")]);
  const expected = data.expected_voluntary + data.expected_involuntary;
  return [
    pageHead("Predictive analytics", "What is likely to happen in the next 30 days, and why",
      "Forecasts add up each renewal's modelled probability. Some model release checks are not yet met, so treat them as indications. All data is simulated."),
    tiles([["Expected renewal losses", count(expected), "next 30 days, direct billing"], ["Choosing to leave", count(data.expected_voluntary)],
      ["Failed payment", count(data.expected_involuntary)], ["Renewal value at risk", bigRupees(dashboard.summary.value_at_risk), "probability × plan price"]]),
    card("Forecast by renewal week", "The last week is partial.", legend(["k1", "Choosing to leave"], ["k2", "Failed payment"]),
      columns({ data: data.weeks, parts: (w) => [w.voluntary, w.involuntary], name: (w) => w.from.slice(5), format: count, width: 960,
        label: "Expected losses by renewal week", tooltip: (w) => `Week from ${w.from}\n${w.due} renewals due\nChoosing to leave ${w.voluntary}\nFailed payment ${w.involuntary}` })),
    card("The knowledge graph at work", "How observed signals become reasons and then one next step for each flagged subscriber. This replays the latest batch; it is not a real-time feed.",
      reasoningReplay(data)),
    targeting(data.points),
    row(card("Where risk sits", "Average chance of losing the renewal by plan and language. Stronger shading means higher, on a 0–50% scale.", heatmap(data.heat)),
      card("What pushes risk up", "Model inputs adding the most risk across flagged subscribers. They explain the score and do not prove cause.",
        bars(data.drivers.map((d) => [capital(words(d.feature)), d.total_log_odds]), (v) => v.toFixed(0)),
        h("p", { class: "muted" }, "Bar length is the summed contribution in log-odds."))),
    card("Subscribers at risk now", "Highest renewal value at risk first.", queueTable(dashboard.priority), h("p", {}, h("a", { href: "#customers" }, "Open the full queue ›"))),
    h("div", { class: "insights" }, dashboard.insights.slice(0, 3).map(insightCard)),
    h("p", {}, h("a", { href: "#insights" }, "All insights ›")),
  ];
}
