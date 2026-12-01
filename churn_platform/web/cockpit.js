"use strict";
// The cockpit: one tab each for subscribers, activity, content, complaints and payments.

const COCKPIT_TABS = [["overview", "Overview"], ["users", "Subscribers"], ["activity", "Activity"],
  ["consumption", "Content consumption"], ["complaints", "Complaints & quality"], ["payments", "Payments"]];

const count = (v) => whole(Math.round(v));
const sumOf = (items) => items.reduce((total, item) => total + item[1], 0);
const named = (pairs, label = (x) => capital(words(x))) => pairs.map(([k, v]) => [label(k), v]);

/* Change against an earlier figure, with an arrow and words rather than colour alone. */
function change(now, before, unit = "vs 4 weeks earlier") {
  if (!before) return "";
  const difference = (now - before) / before;
  return `${difference >= 0 ? "▲" : "▼"} ${pct(Math.abs(difference), 1)} ${unit}`;
}

function kpi(label, value, note, link) {
  return h("a", { class: "card tile kpi", href: link }, h("span", {}, label), h("b", {}, value), h("small", {}, note));
}

async function overviewTab(c) {
  const data = await api("/api/dashboard");
  const o = state.overview, m = data.summary, cliff = data.cliff;
  const weeks = c.activity.weeks, last = weeks[weeks.length - 1], before = weeks[weeks.length - 5];
  const month = c.users.monthly[c.users.monthly.length - 1], previous = c.users.monthly[c.users.monthly.length - 2];
  const failed = c.payments.monthly[c.payments.monthly.length - 1];
  return [
    cliff && h("section", { class: "alert" }, h("div", {}, h("p", { class: "eyebrow" }, `Content cliff in ${daysBetween(o.run.data_through, cliff.ends)} days (assumed date)`),
      h("h2", {}, cliff.title), h("p", { class: "muted" }, `${whole(cliff.accounts)} followers · ${cliff.high_risk} flagged at risk · ${cliff.no_alternative} with no next title found`)),
    h("a", { class: "button", href: `#content/${cliff.id}` }, "See who is affected ›")),
    h("div", { class: "tiles four" },
      kpi("Paying subscribers", count(c.users.current), change(month.paying, previous.paying, "on the month"), "#cockpit/users"),
      kpi("Weekly active viewers", count(last.viewers), change(last.viewers, before.viewers), "#cockpit/activity"),
      kpi("Hours watched last week", count(last.hours), change(last.hours, before.hours), "#cockpit/consumption"),
      kpi("Open complaints", count(c.complaints.open), `oldest ${c.complaints.oldest_open_days} days`, "#cockpit/complaints"),
      kpi("Failed renewals this month", count(failed.recovered + failed.not_recovered), `${count(failed.recovered)} recovered so far`, "#cockpit/payments"),
      kpi("Flagged at risk", count(o.counts.flagged), `of ${count(o.counts.scored)} renewals scored`, "#customers"),
      kpi("Renewal value at risk", bigRupees(m.value_at_risk), `about ${count(m.expected_losses)} expected losses`, "#predict"),
      kpi("Next steps ready", count(m.actions_ready), "after holdout and control", "#predict")),
    row(card("Paying subscribers", "At each month end.", lineChart({ data: c.users.monthly, width: 520, every: 3, name: (d) => d.month, format: count,
      label: "Paying subscribers by month", series: [{ label: "Paying", cls: "s1", value: (d) => d.paying }] })),
    card("Weekly active viewers", "Adult profiles with at least one play.", lineChart({ data: weeks, width: 520, every: 6, name: (d) => d.from.slice(5), format: count,
      label: "Weekly active viewers", series: [{ label: "Viewers", cls: "s1", value: (d) => d.viewers }] }))),
    card("Priority queue", "Highest renewal value at risk first.", queueTable(data.priority), h("p", {}, h("a", { href: "#customers" }, "Open the full queue ›"))),
    row(card("Renewals coming up", null, legend(["k1", "Not flagged"], ["k2", "Flagged at risk"]),
      columns({ data: m.renewal_weeks, parts: (w) => [w.due - w.flagged, w.flagged], name: (w) => w.from.slice(5), format: count,
        label: "Renewals due by week", width: 520, tooltip: (w) => `Week from ${w.from}\n${w.due} due\n${w.flagged} flagged` })),
    card("Data health", "Scoring stops if any check fails.", table(["Check", "Result", "Detail"], o.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Fail", g.detail])))),
    card("Renewal loss over time", "Share of periods due in the following 30 days that were lost.", lossChart(o.losses.by_month)),
  ];
}

function usersTab(c) {
  const u = c.users, known = u.monthly.filter((m) => m.lapsed !== null);
  return [
    tiles([["Paying subscribers", count(u.current)], ["Joined this month", count(u.monthly[u.monthly.length - 1].joined)],
      ["Marketing consent", pct(u.consented / u.current, 0), `${count(u.consented)} subscribers`],
      ["Child profiles", count(u.child_profiles), "not behaviourally profiled"]]),
    card("Subscriber base", "Paying subscribers at each month end. The simulation starts with sign-ups only, so early growth is partly its warm-up.",
      lineChart({ data: u.monthly, every: 2, width: 960, name: (d) => d.month, format: count, label: "Paying subscribers by month",
        series: [{ label: "Paying", cls: "s1", value: (d) => d.paying }] })),
    card("Joining and leaving", `Lapses show only for months whose ${30}-day grace period has passed (up to ${known.length ? known[known.length - 1].month : "none yet"}).`,
      lineChart({ data: u.monthly, every: 2, width: 960, name: (d) => d.month, format: count, label: "Joined and lapsed by month",
        series: [{ label: "Joined", cls: "s1", value: (d) => d.joined }, { label: "Lapsed", cls: "s2", value: (d) => d.lapsed }] })),
    row(card("By plan", null, bars(named(u.by_plan, planLabel))), card("By billing owner", "Partner-billed subscribers are not risk-scored.", bars(named(u.by_billing)))),
    row(card("By language", null, bars(u.by_language)), card("By region", null, bars(u.by_region))),
    card("By tenure", "Time since first sign-up.", bars(u.by_tenure)),
  ];
}

function activityTab(c) {
  const a = c.activity, weeks = a.weeks, last = weeks[weeks.length - 1], before = weeks[weeks.length - 5];
  const perViewer = (w) => (w.viewers ? w.hours / w.viewers : 0);
  const dormant = a.recency.slice(2).reduce((total, item) => total + item[1], 0);
  return [
    tiles([["Weekly active viewers", count(last.viewers), change(last.viewers, before.viewers)],
      ["Hours per active viewer", perViewer(last).toFixed(1), change(perViewer(last), perViewer(before))],
      ["Share active last week", pct(a.recency[0][1] / a.adult_subscribers, 0), "of adult paying subscribers"],
      ["Quiet for over 14 days", count(dormant), pct(dormant / a.adult_subscribers, 0)]]),
    card("Weekly active viewers", "Last 26 weeks.", lineChart({ data: weeks, width: 960, name: (d) => d.from.slice(5), format: count,
      label: "Weekly active viewers", series: [{ label: "Viewers", cls: "s1", value: (d) => d.viewers }] })),
    card("Hours watched each week", "Total and live.", lineChart({ data: weeks, width: 960, name: (d) => d.from.slice(5), format: count, label: "Hours watched by week",
      series: [{ label: "All viewing", cls: "s1", value: (d) => d.hours }, { label: "Live", cls: "s2", value: (d) => d.live_hours }] })),
    row(card("When paying subscribers last watched", "Quiet subscribers are an early warning.", bars(a.recency)),
      card("Hours per active viewer", null, lineChart({ data: weeks, width: 520, every: 6, name: (d) => d.from.slice(5), format: (v) => v.toFixed(1),
        label: "Hours per active viewer", series: [{ label: "Hours", cls: "s1", value: perViewer }] }))),
  ];
}

function consumptionTab(c) {
  const data = c.content, total = sumOf(data.by_type);
  const top = data.top_titles;
  return [
    tiles([["Hours in the last 30 days", count(total)], ["Most watched title", top[0] ? top[0].title : "–", top[0] ? `${count(top[0].hours)} hours` : ""],
      ["Sports share", pct((data.by_type.find((t) => t[0] === "Sports") || ["", 0])[1] / (total || 1), 0), "of viewing hours"]]),
    card("Sports against all viewing", "Hours per week. Sports peaks follow tournament calendars (dates are assumptions).",
      lineChart({ data: c.activity.weeks, width: 960, name: (d) => d.from.slice(5), format: count, label: "Sports and total hours by week",
        series: [{ label: "All viewing", cls: "s1", value: (d) => d.hours }, { label: "Sports", cls: "s2", value: (d) => d.sports_hours }] })),
    row(card("Top titles by hours", "Last 30 days, library viewing excluded.", bars(top.map((t) => [t.title, t.hours]), count)),
      card("Reach and depth", null, table(["Title", "Viewers", "Hours", "Hours per viewer", "Source"], top.map((t) => [
        h("a", { href: `#content/content:${t.id}` }, t.title), count(t.viewers), count(t.hours), (t.hours / t.viewers).toFixed(1), t.featured ? "Featured" : "Invented"])))),
    row(card("Hours by type", null, bars(data.by_type, count)), card("Hours by subscriber language", null, bars(data.by_language, count))),
  ];
}

function complaintsTab(c) {
  const t = c.complaints, weeks = c.activity.weeks, last = weeks[weeks.length - 1];
  const latest = t.monthly[t.monthly.length - 1];
  return [
    tiles([["Open complaints", count(t.open), `oldest ${t.oldest_open_days} days`],
      ["Raised this month", count(t.categories.reduce((n, k) => n + latest[k], 0))],
      ["Rebuffering last week", `${last.rebuffer_pct}%`, "of viewing time"], ["Playback error rate", pct(last.error_rate), "of sessions, last week"]]),
    card("Complaints by month", "Support tickets opened, by category.", legend(["k1", "Playback"], ["k2", "Billing"], ["k3", "Account"]),
      columns({ data: t.monthly, parts: (m) => t.categories.map((k) => m[k]), name: (m) => m.month, every: 2, width: 960, format: count,
        label: "Support tickets by month and category", tooltip: (m) => [m.month, ...t.categories.map((k) => `${capital(k)}: ${m[k]}`)].join("\n") }),
      h("details", {}, h("summary", {}, "Table view"), table(["Month", "Playback", "Billing", "Account"], t.monthly.map((m) => [m.month, ...t.categories.map((k) => m[k])])))),
    row(card("Open now", null, bars(named(t.open_by_category))),
      card("Typical days to resolve", "Median, tickets opened in the last 180 days.", table(["Category", "Days"],
        t.median_days_to_resolve.map(([k, v]) => [capital(k), v === null ? "–" : v])))),
    row(card("Rebuffering", "Share of viewing time, by week.", lineChart({ data: weeks, width: 520, every: 6, name: (d) => d.from.slice(5), format: (v) => `${v.toFixed(1)}%`,
      label: "Rebuffering by week", series: [{ label: "Rebuffering", cls: "s1", value: (d) => d.rebuffer_pct }] })),
    card("Playback errors", "Share of sessions, by week.", lineChart({ data: weeks, width: 520, every: 6, name: (d) => d.from.slice(5), format: (v) => pct(v),
      label: "Playback error rate by week", series: [{ label: "Error rate", cls: "s1", value: (d) => d.error_rate }] }))),
    card("Complaints per 1,000 subscribers by region", "Last 90 days.", bars(t.per_thousand_by_region, (v) => v.toFixed(1))),
    card("Next step", null, h("p", {}, "Resolve open tickets and playback faults before any retention offer."),
      h("a", { href: "#customers?reason=support" }, "See at-risk subscribers with a support reason ›")),
  ];
}

function paymentsTab(c) {
  const months = c.payments.monthly, last = months[months.length - 1];
  const failed = months.reduce((n, m) => n + m.recovered + m.not_recovered, 0), recovered = months.reduce((n, m) => n + m.recovered, 0);
  return [
    tiles([["Failed renewals, 12 months", count(failed)], ["Recovered", pct(recovered / (failed || 1), 0), "within 30 days"],
      ["Failed this month", count(last.recovered + last.not_recovered), "recovery may still be in progress"]]),
    card("Failed renewals and recovery", "By the month the payment failed.", legend(["k1", "Recovered"], ["k2", "Not recovered"]),
      columns({ data: months, parts: (m) => [m.recovered, m.not_recovered], name: (m) => m.month, every: 2, width: 960, format: count,
        label: "Failed renewals by month", tooltip: (m) => `${m.month}\nRecovered ${m.recovered}\nNot recovered ${m.not_recovered}` }),
      h("details", {}, h("summary", {}, "Table view"), table(["Month", "Recovered", "Not recovered"], months.map((m) => [m.month, m.recovered, m.not_recovered])))),
    card("Failure rate by payment method", "Direct billing, periods ending in the last 180 days.", table(["Method", "Failure rate", "Renewals due"],
      c.payments.failure_rate_by_mandate.map(([name, rate, due]) => [capital(words(name)), pct(rate), count(due)]))),
    card("Next step", null, h("a", { href: "#customers?reason=payment" }, "See subscribers with elevated payment risk ›")),
  ];
}

async function cockpitPage(id) {
  const tab = COCKPIT_TABS.some(([key]) => key === id) ? id : "overview";
  const c = await api("/api/cockpit");
  const builders = { overview: overviewTab, users: usersTab, activity: activityTab, consumption: consumptionTab, complaints: complaintsTab, payments: paymentsTab };
  return [
    pageHead("Cockpit", "Your service at a glance", `Latest batch: data through ${state.overview.run.data_through}. All figures are simulated.`),
    h("div", { class: "tabs", role: "navigation", "aria-label": "Cockpit views" }, COCKPIT_TABS.map(([key, label]) =>
      h("a", { href: `#cockpit/${key}`, "aria-current": key === tab ? "page" : null }, label))),
    await builders[tab](c),
  ];
}
