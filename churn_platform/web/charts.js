"use strict";

function bars(items, format = whole) {
  if (!items.length) return h("p", { class: "muted" }, "Nothing to show.");
  const max = Math.max(...items.map((i) => i[1])) || 1;
  return h("div", {}, items.map(([label, value]) => {
    const bar = h("div", { class: "bar" });
    bar.style.width = `${(100 * value) / max}%`;
    return h("div", { class: "bar-row" }, h("span", {}, label), h("div", {}, bar), h("span", {}, format(value)));
  }));
}

const legend = (...items) => h("div", { class: "legend" }, items.map(([cls, label]) => h("span", {}, h("i", { class: `key ${cls}` }), label)));

/* Stacked columns: `parts` returns up to three values per datum, bottom first. */
function columns({ data, parts, name, tooltip, format, label, every = 1, height = 220, width = 720 }) {
  const left = 40, bottom = 24, top = 8;
  const sum = (values) => values.reduce((a, b) => a + b, 0);
  const peak = Math.max(...data.map((d) => sum(parts(d)))) || 1;
  const scale = peak <= 1 ? 0.1 : 10 ** Math.floor(Math.log10(peak));
  const max = Math.ceil(peak / scale) * scale;
  const y = (v) => height - bottom - (v / max) * (height - bottom - top);
  const step = (width - left) / data.length;
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label });
  for (let i = 0; i <= 4; i++) {
    const tick = (max * i) / 4;
    svg.append(s("line", { class: "gridline", x1: left, x2: width, y1: y(tick), y2: y(tick) }),
      s("text", { x: 0, y: y(tick) + 4 }, format(tick)));
  }
  data.forEach((d, i) => {
    const x = left + i * step + step * 0.2, w = step * 0.6;
    let base = 0;
    parts(d).forEach((value, k) => {
      if (value <= 0) return;
      const gap = base > 0 ? 2 : 0; // surface gap between stacked segments
      svg.append(s("rect", { class: `s${k + 1} grow`, x, y: y(base + value), width: w, height: Math.max(1, y(base) - y(base + value) - gap), rx: 2 }));
      base += value;
    });
    if (i % every === 0) svg.append(s("text", { x: x + w / 2, y: height - 6, "text-anchor": "middle" }, name(d)));
    svg.append(hover(s("rect", { class: "hit", x: left + i * step, y: top, width: step, height: height - bottom }), tooltip(d)));
  });
  return h("div", { class: "scroll" }, svg);
}

function lossChart(months) {
  return h("div", {}, legend(["k1", "Voluntary"], ["k2", "Involuntary (failed payment)"]),
    columns({ data: months, parts: (m) => [m.voluntary, m.involuntary], name: (m) => m.name, every: 3, width: 960,
      format: (v) => pct(v, 0), label: "Renewal loss rate by month",
      tooltip: (m) => `${m.name}\nVoluntary ${pct(m.voluntary)}\nInvoluntary ${pct(m.involuntary)}\n${m.due} periods due` }),
    h("details", {}, h("summary", {}, "Table view"), table(["Snapshot month", "Periods due", "Voluntary", "Involuntary"],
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

/* Ring gauge for one probability. */
function gauge(p, caption) {
  const [level, name] = riskLevel(p);
  const radius = 52, around = 2 * Math.PI * radius;
  return h("div", { class: `gauge ${level}` },
    s("svg", { viewBox: "0 0 128 128", role: "img", "aria-label": `${caption}: ${pct(p)} ${name}` },
      s("circle", { class: "ring", cx: 64, cy: 64, r: radius }),
      s("circle", { class: "arc", cx: 64, cy: 64, r: radius, transform: "rotate(-90 64 64)",
        "stroke-dasharray": `${around * (p || 0)} ${around}` }),
      s("text", { x: 64, y: 66, "text-anchor": "middle", class: "big" }, p === null ? "–" : pct(p, 0)),
      s("text", { x: 64, y: 86, "text-anchor": "middle" }, name)),
    h("p", { class: "muted" }, caption));
}

/* Lines on one shared axis. `series` is [{ label, value(d), cls }]. */
function lineChart({ data, series, name, format, label, every = 4, height = 220, width = 720 }) {
  const left = 48, right = 8, bottom = 24, top = 10;
  const peak = Math.max(...data.flatMap((d) => series.map((line) => line.value(d) || 0))) || 1;
  const scale = peak <= 1 ? peak / 4 : 10 ** Math.floor(Math.log10(peak));
  const max = Math.ceil(peak / scale) * scale;
  const x = (i) => left + (i * (width - left - right)) / Math.max(1, data.length - 1);
  const y = (v) => height - bottom - (v / max) * (height - bottom - top);
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", "aria-label": label });
  for (let i = 0; i <= 4; i++) {
    const tick = (max * i) / 4;
    svg.append(s("line", { class: "gridline", x1: left, x2: width - right, y1: y(tick), y2: y(tick) }),
      s("text", { x: 0, y: y(tick) + 4 }, format(tick)));
  }
  data.forEach((d, i) => {
    if ((data.length - 1 - i) % every === 0) svg.append(s("text", { x: x(i), y: height - 6, "text-anchor": i === data.length - 1 ? "end" : "middle" }, name(d)));
  });
  series.forEach((line) => {
    const points = data.map((d, i) => (line.value(d) === null ? null : `${x(i)},${y(line.value(d))}`)).filter(Boolean);
    svg.append(s("polyline", { class: `line ${line.cls}`, pathLength: 1, points: points.join(" ") }));
  });
  const cursor = s("line", { class: "cursor", y1: top, y2: height - bottom, x1: -9, x2: -9 });
  svg.append(cursor);
  const step = (width - left - right) / Math.max(1, data.length - 1);
  data.forEach((d, i) => {
    const hit = s("rect", { class: "hit", x: x(i) - step / 2, y: top, width: step, height: height - bottom });
    hit.addEventListener("pointerenter", () => { cursor.setAttribute("x1", x(i)); cursor.setAttribute("x2", x(i)); });
    hit.addEventListener("pointerleave", () => { cursor.setAttribute("x1", -9); cursor.setAttribute("x2", -9); });
    svg.append(hover(hit, [name(d), ...series.map((line) => `${line.label}: ${line.value(d) === null ? "not yet known" : format(line.value(d))}`)].join("\n")));
  });
  const key = series.length > 1 && legend(...series.map((line) => [line.cls.replace("s", "k"), line.label]));
  return h("div", {}, key, h("div", { class: "scroll" }, svg),
    h("details", {}, h("summary", {}, "Table view"), table(["Period", ...series.map((line) => line.label)],
      data.map((d) => [name(d), ...series.map((line) => (line.value(d) === null ? "–" : format(line.value(d))))]))));
}
