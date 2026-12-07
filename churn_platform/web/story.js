"use strict";
// The story pages: home and the approach.

const section = (eyebrow, title, ...children) => h("section", { class: "band" },
  h("p", { class: "eyebrow" }, eyebrow), h("h2", {}, title), children);
const features = (items, cls = "features") => h("div", { class: cls }, items.map(([name, title, text, extra]) =>
  h("article", { class: "card feature" }, icon(name), h("h3", {}, title), h("p", { class: "muted" }, text), extra)));

function heroGraph() {
  const nodes = [
    ["viewer", 200, 170, "Subscriber", "root"], ["match", 70, 70, "Series ends", ""], ["pay", 60, 270, "Payment risk", ""],
    ["buffer", 205, 305, "Buffering", ""], ["reason", 330, 80, "Why", "why"], ["next", 350, 230, "Next step", "act"], ["title", 210, 45, "Next title", "act"],
  ];
  const links = [["match", "viewer"], ["pay", "viewer"], ["buffer", "viewer"], ["viewer", "reason"], ["reason", "next"], ["viewer", "title"], ["title", "next"]];
  const at = Object.fromEntries(nodes.map((n) => [n[0], n]));
  const svg = s("svg", { class: "hero-graph", viewBox: "0 0 420 350", role: "img", "aria-label": "Signals connect to a subscriber, a reason and a next step" });
  links.forEach(([a, b], i) => {
    const line = s("line", { x1: at[a][1], y1: at[a][2], x2: at[b][1], y2: at[b][2] });
    line.style.animationDelay = `${i * 0.35}s`;
    svg.append(line);
  });
  nodes.forEach(([, x, y, text, cls]) => svg.append(s("g", { class: cls },
    s("circle", { cx: x, cy: y, r: cls === "root" ? 30 : 17 }), s("text", { x, y: y + (cls === "root" ? 48 : 34), "text-anchor": "middle" }, text))));
  return svg;
}

async function homePage() {
  const [data, plan] = await Promise.all([api("/api/dashboard"), strategy()]);
  const fact = (label) => plan.market.facts.find((f) => f.label === label);
  const sc = plan.scale;
  const graph = state.overview.graph;
  const links = Object.values(graph.relations).reduce((a, b) => a + b, 0);
  return [
    h("section", { class: "hero" },
      h("div", {}, h("p", { class: "eyebrow" }, "Customer Intelligence Sentinels"),
        h("h1", {}, "What should we show this viewer next, ", h("span", { class: "grad" }, "and will it keep them?")),
        h("p", { class: "lead" }, "A customer intelligence platform for streaming businesses. Machine learning models predict what each subscriber, household or cohort is likely to do; a knowledge graph connecting viewing, content, billing, acquisition and playback quality explains why and finds the next best step; randomized tests measure what each step is worth."),
        h("div", { class: "actions" }, h("a", { class: "button", href: "#market" }, "Start with the market ›"),
          h("a", { class: "button ghost", href: "#graph" }, "Watch it work"))),
      heroGraph()),
    section("Act 1 · The market moment", "Big, crowded, and shaped by the sports calendar",
      tiles([["India OTT audience", fact("India OTT audience").value, fact("India OTT audience").source],
        ["Paid OTT subscriptions", fact("Active paid OTT subscriptions").value, fact("Active paid OTT subscriptions").source],
        ["Sony LIV paid subscribers", fact("Paid subscribers").value, "last public figure, May 2023"],
        ["New distribution", "Prime Video add-on", "from 21 October 2026"]]),
      h("p", { class: "muted" }, "Champions League nights, a cricket tour just ended, UFC on Sunday mornings, Asia Cup seven months away, regional originals and a free tier with ads. Every tournament that ends takes subscribers with it. ",
        h("a", { href: "#market" }, "See the market, partnerships and reviews ›"))),
    section("Act 2 · Four questions", "Four problems, one question",
      h("blockquote", {}, "For a particular user, profile, household or cohort, what content or experience should the platform present next, through which surface and commercial model, to maximise expected long-term contribution while maintaining user experience?"),
      features([
        ["film", "1 · Content", "What should we acquire, commission and promote? Each title judged on the subscribers it brings in and the ones it keeps.", h("a", { href: "#programming" }, "See the title decisions ›")],
        ["data", "2 · Monetisation", "Who should see ads and who should be asked to pay, and what is each worth over their lifetime?", h("a", { href: "#monetise" }, "See ads versus subscription ›")],
        ["act", "3 · Acquisition", "Which channels bring people who stay and pay, not just sign up?", h("a", { href: "#acquire" }, "See value by channel ›")],
        ["graph", "4 · Retention", "Who is likely to leave, why, and what will keep them? This is the part built end to end.", h("a", { href: "#retain" }, "See retention ›")],
      ]),
      h("p", { class: "muted" }, "The questions share one vocabulary of seven domains: customer, content, consumption, monetisation, acquisition, retention, and experience and device. ",
        h("a", { href: "#ontology" }, "Read the ontology ›"))),
    section("Act 3 · At Sony LIV scale", "A synthetic panel, weighted to the real size",
      tiles([["Paid subscribers simulated", whole(sc.paid_sample), `each stands for ${whole(Math.round(sc.paid_weight))}`],
        ["Free viewers simulated", whole(sc.free_sample), `each stands for ${whole(Math.round(sc.free_weight))} (assumed base)`],
        ["Subscription revenue at scale", crore(sc.paid_revenue_12m_cr), `reported: ${crore(sc.spni_subscription_income_cr.value)}, SPNI FY26`],
        ["Free-tier ad revenue at scale", crore(sc.free_ad_revenue_12m_cr), "assumed CPMs and ad load"]]),
      h("p", { class: "muted" }, "Every person in the simulation is made up. The weights, costs and partner shares are stated assumptions a client would replace with their own numbers. ",
        h("a", { href: "#market" }, "See the calibration ›"))),
    section("The retention problem", "Churn is not one event. It is several different ones.",
      features([
        ["cricket", "The tournament ends", "A subscriber who joined for one competition may have no reason to stay once it is over."],
        ["drama", "The season finishes", "With nothing queued next, a loyal viewer quietly stops opening the app."],
        ["data", "The payment fails", "Some subscribers never chose to leave. Their renewal simply did not go through."],
        ["action", "The stream stutters", "A bad match-day experience calls for a fix and an apology, not a discount."],
      ])),
    section("Why it gets missed", "The same drop in watch time can mean four different things.",
      h("p", { class: "lead" }, "A single risk score cannot tell an ended season from a broken stream or a failing card. Relationships between subscribers, titles, events, plans and service problems can, so the reason travels with the score.")),
    section("Act 4 · Our approach", "Understand, predict, act and prove.",
      features([
        ["graph", "Understand", "A knowledge graph links each subscriber to what they watch, pay and experience.", h("a", { href: "#graph" }, "See the graph ›")],
        ["predict", "Predict", "Machine learning scores each renewal and upgrade using only what was known at the time.", h("a", { href: "#how" }, "Why both ›")],
        ["act", "Act", "A policy picks one next step, within consent, contact limits and holdouts.", h("a", { href: "#customers" }, "See the queue ›")],
        ["prove", "Prove", "Randomized tests show whether an action helps, does nothing or causes harm.", h("a", { href: "#retain" }, "See the test results ›")],
      ])),
    section("Running now, on simulated data", "One batch run of this demo",
      tiles([["Simulated active subscribers", whole(state.overview.counts.active)],
        ["Knowledge graph links", whole(links), `${whole(Object.values(graph.node_types).reduce((a, b) => a + b, 0))} nodes`],
        ["Renewals flagged at risk", whole(state.overview.counts.flagged), `of ${whole(state.overview.counts.scored)} scored`],
        ["Estimated renewal value at risk", bigRupees(data.summary.value_at_risk), "probability × plan price"]])),
    section("Built to be trusted", "What we hold ourselves to",
      features([
        ["check", "No claim without a control group", "A saved subscriber counts only when compared with similar people who were left alone."],
        ["check", "Privacy by design", "Child profiles are not profiled, opt-outs are respected and no discounts go out without sign-off."],
        ["check", "Tested before use", "Every model is tested on later periods than it learned from, against a simple rules baseline."],
      ], "features three")),
  ];
}

function whyBoth(report) {
  const comparisons = Object.values(report.targets).flatMap((r) => r.graph_comparison);
  const helped = comparisons.filter((c) => c.verdict === "graph helps").length;
  const gates = Object.values(report.targets).flatMap((r) => r.gates);
  const passed = gates.filter((g) => g.passed).length;
  return [
    card("What each part does for the four questions", null, table(["Question", "Machine learning", "Knowledge graph", "Experiments"], [
      [h("b", {}, "Content"), "Forecast viewing, sign-ups and renewals each title drives", "Who depends on a title, when its rights end, what replaces it; title, sport, language and talent links", "Lift from promoting or bridging a title"],
      [h("b", {}, "Monetisation"), "Upgrade propensity and lifetime value per viewer", "The viewer's sports and languages against what goes live next month; plan and who bills", "Paywall timing, plan and price tests"],
      [h("b", {}, "Acquisition"), "Predicted lifetime value of each new account", "Channel to campaign to creative to title to cohort, so value traces back to spend", "Incrementality from geo holdouts"],
      [h("b", {}, "Retention"), "Risk of choosing to leave and of a failed payment", "The reason (title ending, payment, playback), the next title, and the guardrails: consent, contact limits, holdouts", "Who is helped and who is harmed by each action"],
    ])),
    h("div", { class: "row" },
      card("What this run shows", null, h("ul", { class: "ticks" }, [
        `Adding graph features to the model improved accuracy in ${helped} of ${comparisons.length} tests; in the rest there was no clear difference. Prediction is mainly the model's job.`,
        "The graph earns its place elsewhere: every score arrives with its reason, the next title to offer, and the rules that decide whether to act at all.",
        "The randomized test shows why measurement matters: the same recommendation helped sports-led viewers and harmed long-tenure light viewers, and averaged to nothing.",
        `${passed} of ${gates.length} model release checks pass. Calibration for renewing annual subscribers needs real volumes to confirm.`,
      ].map((x) => h("li", {}, x)))),
      card("Our recommendation", null, h("ul", { class: "ticks" }, [
        "Use machine learning for every number that ranks people: risk, propensity, lifetime value.",
        "Use the knowledge graph as the shared layer underneath: it feeds the models, explains their scores and chooses the action.",
        "Use randomized holdouts to decide what is worth doing, and feed the results back into both.",
        "Start where the graph adds most: content economics and churn reasons, where relationships between titles, calendars and subscribers decide the answer.",
      ].map((x) => h("li", {}, x))))),
  ];
}

async function howPage() {
  const [data, report, experiments] = await Promise.all([api("/api/dashboard"), api("/api/models"), api("/api/experiments")]);
  const o = state.overview, v = data.volumes;
  const voluntary = report.targets.voluntary.windows;
  const steps = [
    ["data", "Connect your data", "Viewing, subscriptions, payments, support and the content calendar come into one warehouse.",
      ["Playback events and titles", "Plans, renewals and payment attempts", "Support tickets and release calendar"],
      () => table(["Source", "Simulated rows"], [["Subscribers", whole(v.dim_account)], ["Subscription periods", whole(v.subscription_period)],
        ["Play sessions", whole(v.play_session)], ["Payment attempts", whole(v.payment_attempt)], ["Support tickets", whole(v.support_ticket)], ["Titles", whole(v.dim_content)]])],
    ["check", "Check the data first", "Scoring stops if the data is late, incomplete or does not reconcile.",
      ["Freshness and volume", "Missing billing fields", "Billing totals reconcile"],
      () => table(["Check", "Result"], o.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Fail"]))],
    ["graph", "Connect the dots", "The knowledge graph links subscribers, titles, sports, plans, signals, reasons, actions and guardrails.",
      ["Who watches what, and how much", "Which titles are ending", "What could replace them"],
      () => bars(Object.entries(o.graph.node_types).sort((a, b) => b[1] - a[1]).slice(0, 7).map(([k, n]) => [capital(words(k)), n]))],
    ["predict", "Predict the risk", "Separate models for choosing to leave and failing to pay, tested on later periods than they learned from.",
      ["Only information known at the time", "Compared with a simple rules baseline", "Release checks before use"],
      () => table(["Test period", "Rules (PR-AUC)", "Our model (PR-AUC)"], Object.entries(voluntary).map(([w, r]) => [w, num(r.M0.pr_auc), num(r.M1.pr_auc)]))],
    ["act", "Decide the next step", "Each flagged subscriber gets at most one action, or deliberately none.",
      ["Fix problems before marketing", "Respect consent and contact limits", "Keep holdout and control groups"],
      () => bars(o.actions.map(([k, n]) => [actionLabel(k), n]))],
    ["prove", "Prove it and learn", "Outcomes of randomized groups show what works for whom.",
      ["Effect by segment", "Stop actions that harm", "Feed results into the next decision"],
      () => table(["Segment", "Simulated effect"], experiments.map((r) => [capital(words(r.segment)), `${pct(r.difference)} · ${r.verdict}`]))],
  ];
  const detail = h("div", { class: "step-detail card" });
  const buttons = steps.map(([name, title], i) => h("button", { type: "button", class: "step", onclick: () => choose(i) },
    h("em", {}, String(i + 1)), icon(name), h("span", {}, title)));
  function choose(i) {
    const [, title, text, points, evidence] = steps[i];
    buttons.forEach((b, n) => b.setAttribute("aria-pressed", String(n === i)));
    detail.replaceChildren(h("div", {}, h("p", { class: "eyebrow" }, `Step ${i + 1} of ${steps.length}`), h("h2", {}, title),
      h("p", { class: "lead" }, text), h("ul", { class: "ticks" }, points.map((p) => h("li", {}, p)))),
    h("div", {}, h("p", { class: "muted" }, "From this simulated run"), evidence()));
  }
  choose(0);
  return [
    pageHead("Approach", "Machine learning predicts. The knowledge graph explains and connects. Experiments prove.",
      "Neither alone is enough. A model gives a probability without a reason or a next step; a graph gives reasons and relationships but cannot rank millions of subscribers by likelihood. The solution uses both, and measures the result."),
    whyBoth(report),
    h("h2", {}, "Six steps from raw events to a tested next action"),
    h("div", { class: "steps" }, buttons), detail,
    card("Operating rhythm", "The demo runs as a batch. It is not a real-time system.",
      features([
        ["data", "Daily", "Check data gates, score renewals due in 30 days and refresh the queue."],
        ["act", "Weekly", "Review experiment health, complaints and the next two weeks of content."],
        ["prove", "Monthly", "Check calibration, segment performance and spend against measured effect."],
      ], "features three")),
  ];
}
