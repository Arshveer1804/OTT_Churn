"use strict";
// The product pages: dashboard, live graph, customers, insights and content.

const TONES = { urgent: "Act soon", focus: "Opportunity", proof: "Test result", watch: "Watch out" };

function insightCard(item) {
  const title = item.reason ? `${item.title}: ${reasonLabel(item.reason).toLowerCase()}` : item.title;
  return h("article", { class: `card insight ${item.tone}` }, h("span", { class: "pill" }, TONES[item.tone]),
    h("h3", {}, title), h("p", { class: "muted" }, item.evidence),
    h("p", {}, h("b", {}, "Next step: "), item.step), h("a", { href: item.link }, "Open ›"));
}

function queueTable(customers) {
  return table(["Subscriber", "Risk of choosing to leave", "Value at risk", "Renews", "Why", "Recommended next step", "Group"],
    customers.map((c) => [accountLink(c.user_id),
      c.status === "cancel_pending" ? h("span", { class: "pill urgent" }, "Cancel pending") : riskMeter(c.p_voluntary),
      rupees(c.value_at_risk), c.period_end, reasonTags(c.reason_groups), actionLabel(c.recommended_action), armPill(c.experiment_arm)]));
}

async function dashboardPage() {
  const data = await api("/api/dashboard");
  const o = state.overview, c = o.counts, m = data.summary, cliff = data.cliff;
  return [
    pageHead("Dashboard", "Retention command centre", `Latest batch: data through ${o.run.data_through}. All figures are simulated.`),
    cliff && h("section", { class: "alert" }, h("div", {}, h("p", { class: "eyebrow" }, `Content cliff in ${daysBetween(o.run.data_through, cliff.ends)} days (assumed date)`),
      h("h2", {}, cliff.title), h("p", { class: "muted" }, `${whole(cliff.accounts)} followers · ${cliff.high_risk} flagged at risk · ${cliff.no_alternative} with no next title found`)),
    h("a", { class: "button", href: `#content/${cliff.id}` }, "See who is affected ›")),
    tiles([["Active subscribers", whole(c.active)], ["Renewals scored", whole(c.scored), "direct billing, due in 30 days"],
      ["Flagged at risk", whole(c.flagged), `${pct(c.flagged / (c.scored || 1), 0)} of scored`],
      ["Renewal value at risk", bigRupees(m.value_at_risk), `about ${whole(m.expected_losses)} expected losses`],
      ["Next steps ready", whole(m.actions_ready), "after holdout and control"]]),
    row(card("How risk is spread", "Chance of losing the renewal for either reason.",
      columns({ data: m.risk_bands, parts: (b) => [b.accounts, 0], name: (b) => b.band, format: (v) => whole(Math.round(v)),
        label: "Renewals by risk band", width: 520, tooltip: (b) => `${b.band}\n${b.accounts} renewals` })),
    card("Renewals coming up", null, legend(["k1", "Not flagged"], ["k2", "Flagged at risk"]),
      columns({ data: m.renewal_weeks, parts: (w) => [w.due - w.flagged, w.flagged], name: (w) => w.from.slice(5), format: (v) => whole(Math.round(v)),
        label: "Renewals due by week", width: 520, tooltip: (w) => `Week from ${w.from}\n${w.due} due\n${w.flagged} flagged` }))),
    card("Priority queue", "Highest renewal value at risk first.", queueTable(data.priority), h("p", {}, h("a", { href: "#customers" }, "Open the full queue ›"))),
    row(card("Why subscribers are flagged", "One subscriber can have several reasons.", bars(o.reasons.map(([k, v]) => [reasonLabel(k), v]))),
      card("Recommended next steps", "Includes control-group subscribers, who receive nothing.", bars(o.actions.map(([k, v]) => [actionLabel(k), v])))),
    card("Renewal loss over time", "Share of periods due in the following 30 days that were lost.", lossChart(o.losses.by_month)),
    row(card("Value at risk by plan", null, table(["Plan", "Renewals scored", "Value at risk"], m.plans.map((p) => [planLabel(p.plan), whole(p.accounts), bigRupees(p.value_at_risk)]))),
      card("Data health", "Scoring stops if any check fails.", table(["Check", "Result", "Detail"], o.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Fail", g.detail])))),
  ];
}

async function graphPage(id) {
  const [tour, items] = await Promise.all([api("/api/tour"), api("/api/content")]);
  const selected = id || (tour[0] && tour[0].user_id);
  const head = pageHead("Live graph", "Watch the knowledge graph reach a decision",
    "A replay of the real links created by the latest batch run. Pick an example, then play, pause or step through it.");
  if (!selected) return [head, card("No examples yet", "No subscriber currently has an action to carry out.")];
  const { score, graph } = await api(`/api/account/${encodeURIComponent(selected)}`);
  const titles = items.filter((i) => i.followers >= 10);
  const stage = h("div", { class: "ripple-stage" }), facts = h("div", {});
  const picker = h("select", { "aria-label": "Title", onchange: (e) => ripple(e.target.value) },
    titles.map((i) => h("option", { value: i.id }, `${i.title} (${i.followers} followers)`)));
  async function ripple(contentId) {
    const network = await api(`/api/network/${encodeURIComponent(contentId)}`);
    const risky = network.followers.filter((f) => f.high_risk).length;
    stage.replaceChildren(rippleChart(network));
    facts.replaceChildren(h("h3", {}, `If ${network.title} ended today`),
      h("p", {}, `Across all ${whole(network.total)} followers, ${network.flagged} are flagged at risk and ${network.no_alternative} have no other title to point to.`),
      h("p", { class: "muted" }, `The picture is a sample: ${network.followers.length} followers, including ${risky} of those flagged.`),
      h("ul", { class: "key-list" }, h("li", {}, h("i", { class: "key critical" }), "Flagged at risk (inner ring)"),
        h("li", {}, h("i", { class: "key warning" }), "Watch or raised risk"), h("li", {}, h("i", { class: "key ok" }), "Low risk"),
        h("li", {}, h("i", { class: "key none" }), "Not risk-scored"), h("li", {}, "■ Square: no next title found")),
      h("p", { class: "muted" }, "Hover a point for details. Select it to open the subscriber."));
  }
  const soonest = titles.find((i) => i.kind === "tournament" && i.featured && i.on_air) || titles[0];
  if (soonest) { picker.value = soonest.id; await ripple(soonest.id); }
  return [
    head,
    h("div", { class: "chips" }, tour.map((t) => h("a", { class: "chip-link", href: `#graph/${t.user_id}`, "aria-current": t.user_id === selected ? "true" : null },
      h("b", {}, actionLabel(t.action)), h("span", {}, t.user_id)))),
    card(null, null, walkthrough(score, graph), h("p", {}, h("a", { href: `#customer/${score.user_id}` }, "Open this subscriber's full view ›"))),
    card("Ripple view: when a title ends", "One title and the subscribers who depend on it.", picker, h("div", { class: "ripple-wrap" }, stage, facts)),
  ];
}

async function customersPage(params) {
  const query = new URLSearchParams(params);
  const data = await api(`/api/customers?${query}`);
  const search = h("input", { name: "search", placeholder: "Subscriber id", value: query.get("search") || "", "aria-label": "Subscriber id" });
  const select = (name, label, options) => h("select", { name, "aria-label": label }, h("option", { value: "" }, label),
    options.map(([v, t]) => h("option", { value: v, selected: query.get(name) === v ? "" : null }, t)));
  const form = h("form", { onsubmit: (e) => {
    e.preventDefault();
    location.hash = `#customers?${new URLSearchParams([...new FormData(e.target)].filter(([, v]) => v))}`;
  } }, search,
  select("reason", "All reasons", Object.entries(state.overview.labels.reasons).filter(([k]) => k !== "billing_context")),
  select("action", "All next steps", Object.entries(state.overview.labels.actions)), h("button", { type: "submit" }, "Filter"));
  return [
    pageHead("At-risk customers", "Who needs attention, and what to do",
      "Highest renewal value at risk first. Cancel-pending subscribers carry no risk score, so they come last: choose the cancel-flow next step to see them. Partner-billed and child profiles are not scored."),
    card(null, `${whole(data.total)} match. Showing ${data.customers.length}.`, form,
      data.customers.length ? queueTable(data.customers) : h("p", { class: "muted" }, "No subscribers match these filters.")),
  ];
}

function draftMessage(score) {
  const title = score.bridge && score.bridge.title;
  const drafts = {
    content_bridge: ["Message draft", `Your next watch: ${title}. Add it to your list so you do not miss it.`],
    payment_fix_link: ["Message draft", `Your renewal on ${score.period_end} may not go through. Check your payment method in one step.`],
    fix_quality_first: ["Service task", "Investigate recent playback problems, then apologise. Do not include any sales message."],
    activation_deeplink: ["Message draft", title ? `Start here: ${title}. One tap takes you straight to it.` : "Pick up the title you joined for. One tap takes you straight to it."],
    resolve_ticket: ["Support task", "Contact the subscriber about the open ticket and close it."],
    content_reminder: ["Message draft", title ? `Picked for you: ${title}.` : "New episodes and matches picked for you are waiting."],
    save_flow: ["In the cancel flow", "Show one relevant option. Cancelling stays one clear step away."],
  };
  return drafts[score.recommended_action];
}

function nextStep(score) {
  const draft = score.execute && draftMessage(score);
  const blocked = score.blocked_by.map((b) => state.overview.labels.constraints[b]);
  const why = score.execute ? "Passed the guardrails and is in the group to act on."
    : score.experiment_arm === "control" ? "Do not contact: control group, used to measure whether the action works."
    : score.experiment_arm === "global_holdout" ? "Do not contact: global holdout, never targeted."
    : blocked.length ? `Do not act: ${blocked.join("; ")}.` : "No action is recommended.";
  return h("section", { class: `next-step ${score.execute ? "go" : "hold"}` },
    h("p", { class: "eyebrow" }, "Recommended next step"), h("h2", {}, actionLabel(score.recommended_action)),
    h("p", {}, armPill(score.experiment_arm), " ", why),
    draft && h("blockquote", {}, h("b", {}, draft[0]), h("p", {}, draft[1]), h("small", {}, "Draft only. Nothing is sent from this demo.")),
    score.bridge && h("p", { class: "muted" }, `Next title found in the graph: ${score.bridge.title}, ${score.bridge.starts} to ${score.bridge.ends} (assumed dates).`),
    h("p", { class: "muted" }, "Rupee value of acting is not estimated until response models are validated."));
}

async function customerPage(id) {
  const { score, graph } = await api(`/api/account/${encodeURIComponent(id)}`);
  const label = Object.fromEntries(graph.nodes.map((n) => [n.id, n.label]));
  const signalName = (x) => label[`signal:${x}`] || words(x);
  const days = daysBetween(state.overview.run.data_through, score.period_end);
  return [
    h("p", {}, h("a", { href: "#customers" }, "‹ Back to the queue")),
    pageHead("Subscriber view", score.user_id,
      `${planLabel(score.plan_id)} · ${words(score.billing_owner)} billing, ${words(score.mandate_type)} · member since ${score.member_since} · ${score.language}`),
    h("div", { class: "profile" },
      card(null, null, gauge(score.p_voluntary, "Chance of choosing to leave"),
        tiles([["Renews in", `${days} days`, score.period_end], ["Payment risk", pct(score.p_involuntary)], ["Value at risk", rupees(score.value_at_risk), `plan price ${rupees(score.price)}`]])),
      nextStep(score)),
    row(card("Viewing over 12 weeks", "Hours watched each week, oldest first.",
      score.activity.length ? columns({ data: score.activity.map((hours, i) => ({ hours, ago: 11 - i })), parts: (d) => [d.hours, 0], name: (d) => (d.ago ? `${d.ago}w` : "now"),
        format: (v) => v.toFixed(v < 4 ? 1 : 0), label: "Weekly viewing hours", width: 520, every: 2, tooltip: (d) => `${d.ago ? `${d.ago} weeks ago` : "Latest week"}\n${d.hours} hours` })
        : h("p", { class: "muted" }, "Child profile: viewing is not profiled.")),
    card("Why", "Facts observed, and what each one means.", score.signals.length ? h("ol", { class: "chain" }, score.signals.map((x) => {
      const reason = graph.edges.find((e) => e.source === `signal:${x.id}` && e.relation === "INDICATES");
      return h("li", {}, h("b", {}, signalName(x.id)), h("span", { class: "muted" }, x.detail),
        reason && h("span", { class: "tag" }, `→ ${label[reason.target]}`));
    })) : h("p", { class: "muted" }, "No warning signals."))),
    card("This subscriber in the knowledge graph", score.adult ? "Hover or tab to a node to trace its links." : "Child profile: behavioural links are not stored.",
      graphChart(graph).element, score.adult && h("p", {}, h("a", { href: `#graph/${score.user_id}` }, "Replay this decision step by step ›"))),
    h("details", {}, h("summary", {}, "Model drivers (explain the score, not the cause)"),
      score.drivers.length ? table(["Feature", "Value", "Log-odds"], score.drivers.map((d) => [words(d.feature), d.value, (d.log_odds > 0 ? "+" : "") + num(d.log_odds, 2)]))
        : h("p", { class: "muted" }, "This account is not model-scored.")),
  ];
}

async function insightsPage() {
  const data = await api("/api/dashboard");
  return [
    pageHead("Insights", "What the latest run is telling you",
      "Written automatically from this batch's scores, graph and tests. Simulated data throughout."),
    h("div", { class: "insights" }, data.insights.map(insightCard)),
    card("19 November joiners", "Monthly subscribers who joined as the tour started reach first renewal around 19 December. They are tagged in the graph.",
      tiles([["Subscribers tagged", state.overview.cohort.accounts], ["In the global holdout", state.overview.cohort.holdout]])),
  ];
}

const COLLECTIONS = ["Sports", "Originals", "TV shows", "New releases", "Regional"];

async function contentPage(id) {
  const items = await api("/api/content");
  const selected = id || items[0].id;
  const impact = await api(`/api/exposure/${encodeURIComponent(selected)}`);
  const rails = COLLECTIONS.map((name) => {
    const members = items.filter((i) => i.collection === name);
    return members.length > 0 && card(name, null, h("div", { class: "rail" }, members.map((i) =>
      h("a", { class: "poster", href: `#content/${i.id}`, "aria-current": i.id === selected ? "true" : null },
        artwork(i), h("span", { class: i.featured ? "badge" : "badge plain" }, i.featured ? "Featured" : "Invented"), h("strong", {}, i.title),
        h("span", {}, `${i.followers} followers`, h("br"), i.on_air ? `On air to ${i.ends}` : `Starts ${i.starts}`)))));
  });
  return [
    pageHead("Content impact", "Which titles keep subscribers, and what happens when they end",
      "Select a title. Followers give it at least 20% of recent viewing. Dates are assumptions."),
    rails,
    h("div", { id: "impact" }),
    card(`If ${impact.title} ended or lost rights`, "What its followers would have left, based on current graph links.",
      tiles([["Followers", impact.accounts], ["Followers flagged at risk", impact.high_risk], ["No alternative found", impact.no_alternative]])),
    row(card("Best alternative for followers", null, bars(impact.alternatives)),
      card("Highest-risk followers", "Only model-scored subscribers are listed.",
        impact.top_accounts.length ? table(["Subscriber", "Voluntary risk", "Share of viewing", "Alternative"],
          impact.top_accounts.map((a) => [accountLink(a.user_id), pct(a.p_voluntary), pct(a.share, 0), a.alternative || "None"]))
          : h("p", { class: "muted" }, "None."))),
    h("details", {}, h("summary", {}, "All titles as a table"), table(["Title", "Source", "Type", "Window", "Followers"],
      items.map((i) => [h("a", { href: `#content/${i.id}` }, i.title), i.featured ? "Featured" : "Invented", i.kind, `${i.starts} to ${i.ends}`, i.followers]))),
  ];
}
