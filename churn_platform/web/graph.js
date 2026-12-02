"use strict";
// Knowledge graph drawings: one subscriber's neighbourhood, a step-by-step replay
// of it, and the followers of one title.

const COLUMNS = [
  ["Context", ["plan", "mandate", "billing", "cohort", "sport", "channel", "campaign", "device"]],
  ["Content", ["content"]], ["Subscriber", ["account"]], ["Signals", ["signal"]],
  ["Reasons", ["reason"]], ["Actions", ["action"]], ["Guardrails", ["constraint"]],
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

/* Returns { element, show(nodeIds or null) }. */
function graphChart(graph) {
  const colWidth = 160, boxWidth = 136, boxHeight = 48, gap = 12, head = 26;
  const grouped = COLUMNS.map(([, types]) => graph.nodes.filter((n) => types.includes(n.type)));
  const tallest = Math.max(...grouped.map((c) => c.length));
  const height = head + tallest * (boxHeight + gap);
  const at = {};
  grouped.forEach((nodes, c) => {
    const offset = head + ((tallest - nodes.length) * (boxHeight + gap)) / 2;
    nodes.forEach((n, i) => { at[n.id] = { x: c * colWidth + 12, y: offset + i * (boxHeight + gap), c }; });
  });
  const svg = s("svg", { class: "graph", viewBox: `0 0 ${COLUMNS.length * colWidth} ${height}`, role: "group", "aria-label": "Knowledge graph around this subscriber" });
  COLUMNS.forEach(([title], c) => svg.append(s("text", { class: "heading", x: c * colWidth + 12, y: 14 }, title)));
  const edges = graph.edges.map((edge) => {
    const a = at[edge.source], b = at[edge.target];
    const forward = a.c <= b.c;
    const x1 = a.x + (forward ? boxWidth : 0), x2 = b.x + (forward ? 0 : boxWidth);
    const y1 = a.y + boxHeight / 2, y2 = b.y + boxHeight / 2, mid = (x1 + x2) / 2;
    const path = s("path", { class: "edge", pathLength: 1, d: `M${x1},${y1} C${mid},${y1} ${mid},${y2} ${x2},${y2}` });
    svg.append(path);
    return { edge, path };
  });
  let visible = null; // null means everything
  const shown = (id) => !visible || visible.has(id);
  const paint = (focus) => edges.forEach(({ edge, path }) => {
    const on = focus && (edge.source === focus || edge.target === focus);
    const hidden = !(shown(edge.source) && shown(edge.target));
    path.setAttribute("class", `edge${hidden ? " hidden" : on ? " on" : focus ? " off" : visible ? " drawn" : ""}`);
  });
  const groups = {};
  for (const node of graph.nodes) {
    const p = at[node.id];
    const related = graph.edges.filter((e) => e.source === node.id || e.target === node.id)
      .map((e) => words(e.relation.toLowerCase()) + (e.props.detail ? ` (${e.props.detail})` : "")
        + (e.props.share ? ` (${pct(e.props.share, 0)} of viewing)` : ""));
    const open = () => { if (node.type === "content") location.hash = `#content/${node.id}`; };
    const lines = wrap(node.label);
    const group = s("g", {
      class: `node ${node.type}${node.id === graph.root ? " root" : ""}`, tabindex: 0,
      "aria-label": `${node.type} ${node.label}`, onclick: open,
      onkeydown: (e) => { if (e.key === "Enter") open(); },
      onpointerenter: () => paint(node.id), onpointerleave: () => paint(null),
      onfocus: () => paint(node.id), onblur: () => paint(null),
    },
      s("rect", { x: p.x, y: p.y, width: boxWidth, height: boxHeight, rx: 8 }),
      lines.map((line, i) => s("text", { x: p.x + 8, y: p.y + boxHeight / 2 + 4 + (i - (lines.length - 1) / 2) * 13 }, line)));
    hover(group, `${node.type}: ${node.label}\n${[...new Set(related)].slice(0, 6).join("\n")}`);
    groups[node.id] = group;
    svg.append(group);
  }
  const show = (ids) => {
    visible = ids;
    for (const [id, group] of Object.entries(groups)) group.classList.toggle("hidden", !shown(id));
    paint(null);
  };
  const label = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));
  const element = h("div", {}, h("div", { class: "scroll" }, svg),
    h("details", {}, h("summary", {}, "Relationships as a table"), table(["From", "Relationship", "To"],
      graph.edges.map((e) => [label[e.source], words(e.relation.toLowerCase()), label[e.target]]))));
  return { element, show };
}

/* Steps that replay how the graph reaches a decision for one subscriber. */
function walkSteps(score, graph) {
  const label = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));
  const targets = (relation) => graph.edges.filter((e) => e.source === graph.root && e.relation === relation).map((e) => e.target);
  const ofType = (types) => graph.nodes.filter((n) => types.includes(n.type)).map((n) => n.id);
  const names = (ids) => ids.map((id) => label[id]).join(", ") || "none";
  const watched = targets("WATCHED"), signals = targets("EXHIBITS"), reasons = targets("AT_RISK_FOR");
  const actions = targets("RECOMMENDED"), bridge = targets("BRIDGE_TO");
  const outcome = score.execute ? "This subscriber is in the group to act on. Nothing is actually sent from the demo."
    : "This subscriber is held back so the effect can be measured.";
  return [
    ["Start with one subscriber", `${score.user_id} renews on ${score.period_end}. Voluntary-loss risk is ${pct(score.p_voluntary)}.`, [graph.root]],
    ["Add what they pay for", `${names([...targets("SUBSCRIBES_TO"), ...targets("PAYS_WITH"), ...targets("BILLED_BY")])}.`,
      [...targets("SUBSCRIBES_TO"), ...targets("PAYS_WITH"), ...targets("BILLED_BY"), ...targets("IN_COHORT")]],
    ["Add what they watch", `Recent viewing: ${names(watched)}.`, [...watched, ...ofType(["sport"])]],
    ["Notice what changed", `Observed facts: ${names(signals)}.`, signals],
    ["Explain what it means", `Reasons raising this risk: ${names(reasons)}.`, [...reasons, ...ofType(["reason"])]],
    ["Choose the next step", actions.length ? `Playbook: ${names(actions)}.` : "No playbook applies.", actions],
    ["Check the guardrails", `Consent, holdout and contact limits are checked before anything happens. ${outcome}`, ofType(["constraint"])],
    ["Point to what comes next", score.bridge ? `${score.bridge.title} is a relevant title that keeps running (assumed dates).`
      : "No suitable next title was found, so none is suggested.", bridge],
  ];
}

function walkthrough(score, graph) {
  const chart = graphChart(graph);
  const steps = walkSteps(score, graph);
  const title = h("h3", {}), text = h("p", {}), count = h("span", { class: "muted" });
  const dots = h("div", { class: "dots" }, steps.map((step, i) =>
    h("button", { type: "button", "aria-label": `Step ${i + 1}: ${step[0]}`, onclick: () => { stop(); go(i); } })));
  let at = 0, timer = null;
  const play = h("button", { type: "button", onclick: () => (timer ? stop() : start()) });
  function go(i) {
    at = i;
    chart.show(new Set(steps.slice(0, i + 1).flatMap((step) => step[2])));
    title.textContent = steps[i][0];
    text.textContent = steps[i][1];
    count.textContent = `Step ${i + 1} of ${steps.length}`;
    [...dots.children].forEach((dot, n) => dot.classList.toggle("on", n <= i));
  }
  function stop() { clearInterval(timer); timer = null; play.textContent = at === steps.length - 1 ? "↻ Replay" : "▶ Play"; }
  function start() {
    if (at === steps.length - 1) go(0);
    play.textContent = "❚❚ Pause";
    timer = setInterval(() => { if (at < steps.length - 1) go(at + 1); if (at === steps.length - 1) stop(); }, 2600);
  }
  state.cleanup.push(() => clearInterval(timer));
  go(0);
  if (reducedMotion()) stop(); else start();
  return h("div", { class: "walk" },
    h("div", { class: "narrator" }, h("div", {}, count, title, text), h("div", { class: "controls" },
      h("button", { type: "button", class: "ghost", onclick: () => { stop(); go(Math.max(0, at - 1)); stop(); } }, "‹ Back"),
      play,
      h("button", { type: "button", class: "ghost", onclick: () => { stop(); go(Math.min(steps.length - 1, at + 1)); stop(); } }, "Next ›"))),
    dots, chart.element);
}

/* One title in the middle, its followers around it, coloured by risk. */
function rippleChart(network) {
  const size = 640, middle = size / 2;
  const svg = s("svg", { class: "ripple", viewBox: `0 0 ${size} ${size}`, role: "group", "aria-label": `Followers of ${network.title}` });
  network.followers.forEach((f, i) => {
    const ring = f.high_risk ? 0 : 1 + (i % 2);
    const radius = 150 + ring * 70;
    const angle = (i * 2.39996) % (2 * Math.PI); // golden angle spreads points evenly
    const x = middle + radius * Math.cos(angle), y = middle + radius * Math.sin(angle);
    const level = f.high_risk ? "critical" : f.p_voluntary === null ? "none" : riskLevel(f.p_voluntary)[0];
    const line = s("line", { class: `spoke ${level}`, x1: middle, y1: middle, x2: x, y2: y });
    const mark = f.alternative
      ? s("circle", { class: `dot ${level}`, cx: x, cy: y, r: f.high_risk ? 8 : 6 })
      : s("rect", { class: `dot ${level}`, x: x - 6, y: y - 6, width: 12, height: 12 });
    line.style.animationDelay = mark.style.animationDelay = `${i * 12}ms`;
    const link = s("a", { href: `#customer/${f.user_id}`, "aria-label": `Subscriber ${f.user_id}` }, mark);
    hover(link, `${f.user_id}\n${f.p_voluntary === null ? "Not risk-scored" : `Risk ${pct(f.p_voluntary)}`}\n${f.alternative ? `Next title: ${f.alternative}` : "No next title found"}`);
    svg.append(line, link);
  });
  svg.append(s("circle", { class: "core", cx: middle, cy: middle, r: 96 }),
    ...wrap(network.title, 16).map((text, i, all) => s("text", { class: "core-label", x: middle, y: middle + 5 + (i - (all.length - 1) / 2) * 22, "text-anchor": "middle" }, text)));
  return svg;
}
