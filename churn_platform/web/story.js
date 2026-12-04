"use strict";
// The story pages: home, how it works, evidence, value and pilot.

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
      h("div", {}, h("p", { class: "eyebrow" }, "Kortex · The brain over your customer data"),
        h("h1", {}, "What should we show this viewer next, ", h("span", { class: "grad" }, "and will it keep them?")),
        h("p", { class: "lead" }, "Kortex is a customer intelligence platform for streaming businesses. It connects viewing, content, billing, acquisition and playback quality in one knowledge graph, so a single question about one subscriber, household or cohort gets an answer with its reason. Today the demo goes deepest on churn: who is about to leave, why, and what to do next."),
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
        ["predict", "Predict", "Models score each renewal using only what was known at the time.", h("a", { href: "#predict" }, "See the predictions ›")],
        ["act", "Act", "A policy picks one next step, within consent, contact limits and holdouts.", h("a", { href: "#customers" }, "See the queue ›")],
        ["prove", "Prove", "Randomized tests show whether an action helps, does nothing or causes harm.", h("a", { href: "#proof" }, "See the evidence ›")],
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
        ["check", "Honest about limits", "The evidence page shows which checks the models pass and which they do not yet."],
      ], "features three")),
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
    pageHead("How it works", "Six steps from raw events to a tested next action", "Select a step to see what goes in and what comes out."),
    h("div", { class: "steps" }, buttons), detail,
    card("Operating rhythm", "The demo runs as a batch. It is not a real-time system.",
      features([
        ["data", "Daily", "Check data gates, score renewals due in 30 days and refresh the queue."],
        ["act", "Weekly", "Review experiment health, complaints and the next two weeks of content."],
        ["prove", "Monthly", "Check calibration, segment performance and spend against measured effect."],
      ], "features three")),
  ];
}

async function proofPage() {
  const [report, experiments] = await Promise.all([api("/api/models"), api("/api/experiments")]);
  const targets = Object.values(report.targets);
  const gate = (target, i) => report.targets[target].gates[i].passed;
  const helped = targets.length && experiments.find((r) => r.segment === "sports_led");
  const harmed = experiments.find((r) => r.segment === "long_tenure_light");
  const comparisons = targets.flatMap((t) => t.graph_comparison);
  const graphVerdict = comparisons.every((c) => c.verdict === "no clear difference") ? "Not shown"
    : comparisons.every((c) => c.verdict === "graph helps") ? "Yes" : "Mixed";
  const verdict = (title, answer, tone, text) => h("article", { class: `card verdict ${tone}` },
    h("p", { class: "muted" }, title), h("b", {}, answer), h("p", { class: "muted" }, text));
  const yes = (ok) => (ok ? ["✓ Yes", "ok"] : ["✕ Not yet", "warning"]);
  const signed = (x) => (x > 0 ? "+" : "") + num(x);
  const blocks = Object.entries(report.targets).map(([target, result]) => card(
    `${capital(target)} loss model`, "M0 is a rules baseline, M1 is regularised logistic regression. Both are tested on later time windows.",
    table(["Window", "Model", "Rows", "Base rate", "PR-AUC", "ROC-AUC", "Top-decile lift", "Brier"],
      Object.entries(result.windows).flatMap(([name, w]) => ["M0", "M1"].map((m) => [name, m, w[m].rows, pct(w[m].base_rate),
        num(w[m].pr_auc), num(w[m].roc_auc), num(w[m].top_decile_lift, 2), num(w[m].brier)]))),
    h("h3", {}, "Predicted against actual, by billing segment"),
    table(["Window", "Segment", "Rows", "Predicted", "Actual", "Sampling error (95%)"], Object.entries(result.windows).flatMap(([name, w]) =>
      w.segments.map((g) => [name, g.segment, g.rows, pct(g.predicted), pct(g.actual), g.margin === undefined ? "–" : `± ${pct(g.margin)}`]))),
    h("h3", {}, "Release checks"),
    table(["Check", "Result"], result.gates.map((g) => [g.name, g.passed ? "✓ Pass" : "✕ Not met"]))));
  return [
    pageHead("Evidence", "What this demo can show, and what it cannot yet",
      "These results come from simulated data with effects built into it. They show the method works end to end. They are not proof of results for a real service."),
    h("div", { class: "tiles" },
      verdict("Voluntary model beats simple rules?", ...yes(gate("voluntary", 0)), "On PR-AUC in both later periods."),
      verdict("Finds twice as many leavers as chance?", ...yes(gate("voluntary", 1)), "In the highest-risk 10%, both periods."),
      verdict("Probabilities accurate for every plan type?", ...yes(gate("voluntary", 2)), "Within 10%, or within sampling error, for monthly and annual."),
      verdict("Failed-payment model passes every check?", ...yes(report.targets.involuntary.gates.every((g) => g.passed)),
        "Card expiry and paused UPI mandates give warning before renewal."),
      verdict("Graph features improve prediction?", graphVerdict, graphVerdict === "Yes" ? "ok" : "warning", "Today the graph earns its place through explanation and next steps."),
      helped && harmed && verdict("Does targeting matter?", "Yes, in the test", "ok",
        `Sports-led ${pct(helped.difference)}, long-tenure light viewers +${pct(harmed.difference)} loss.`)),
    card("How the release checks work, and what is still open", null, h("ul", { class: "ticks" }, [
      "Calibration passes when the predicted loss rate is within 10% of actual, or within the 95% sampling error of the actual rate. A segment with three losses cannot be held to 10%; a segment with thousands still is.",
      "Failed payments are predictable only when there is warning. The simulation now includes the warnings real billing systems see, a card expiring before renewal and a UPI mandate paused or capped, as planted effects.",
      "The simulated history starts in December 2023, so the models have seen annual subscribers reach a second renewal.",
      "Still open: renewing annual subscribers are hard to calibrate. Hundreds of rows per window are not enough to pin their rate down, so a pilot should check this segment on real volumes first.",
    ].map((x) => h("li", {}, x)))),
    card("Retention KPIs", "The retention measures from the ontology research that this simulation can compute. Definitions are in the ontology page.",
      retentionKpiTable(), h("p", {}, h("a", { href: "#ontology" }, "See the full ontology ›"))),
    card("Randomized content-recommendation test", "Treatment minus control loss rate, with 95% intervals. The effects were planted in the simulation.",
      effectChart(experiments), table(["Segment", "Treatment", "Control", "Difference", "Verdict"], experiments.map((r) => [words(r.segment),
        `${pct(r.treatment_loss)} of ${r.treatment_n}`, `${pct(r.control_loss)} of ${r.control_n}`, pct(r.difference), r.verdict]))),
    card("Do graph features improve prediction?",
      `The same model trained with and without ${report.graph_features.map(words).join(", ")}. A difference counts only if its 95% interval stays on one side of zero.`,
      table(["Loss type", "Window", "PR-AUC with graph", "PR-AUC without", "Difference", "95% interval", "Verdict"],
        Object.entries(report.targets).flatMap(([target, result]) => result.graph_comparison.map((c) => [target, c.window, num(c.with_graph),
          num(c.without_graph), signed(c.difference), `${signed(c.low)} to ${signed(c.high)}`, c.verdict])))),
    blocks,
  ];
}

function calculator() {
  const fields = [["base", "Eligible paid subscribers", 1000000, 10000], ["revenue", "Net annual revenue per subscriber (₹)", 1000, 50],
    ["reduction", "Churn reduction (percentage points)", 1, 0.1], ["offers", "Offer and messaging cost per year (₹)", 0, 100000],
    ["running", "Platform and operating cost per year (₹)", 0, 100000]];
  const inputs = {}, output = h("div", { class: "result" });
  function update() {
    const value = Object.fromEntries(fields.map(([key]) => [key, Math.max(0, Number(inputs[key].value) || 0)]));
    const saved = value.base * Math.min(100, value.reduction) / 100;
    const gross = saved * value.revenue, net = gross - value.offers - value.running;
    output.replaceChildren(h("p", { class: "muted" }, "Net first-year value in this scenario"), h("b", {}, bigRupees(net)),
      table(["", ""], [["Subscribers kept", whole(Math.round(saved))], ["Retained revenue before costs", bigRupees(gross)],
        ["Costs entered", bigRupees(value.offers + value.running)]]));
  }
  const form = h("form", { class: "calc", oninput: update, onsubmit: (e) => e.preventDefault() },
    fields.map(([key, label, start, step]) => {
      inputs[key] = h("input", { type: "number", min: 0, step, value: start, id: `calc-${key}` });
      return h("label", { for: `calc-${key}` }, label, inputs[key]);
    }));
  update();
  return card("Scenario calculator", "Your assumptions, not a forecast. Retained revenue = subscribers × churn reduction × annual revenue; costs are then subtracted.",
    h("div", { class: "row" }, form, output));
}

function pilotPage() {
  const phases = [
    ["Weeks 1–4", "Discover", "Agree the churn definition, map data and consent, and pick one cohort.", "Data coverage and label quality"],
    ["Weeks 5–8", "Build", "Load your data into the graph, build features and baseline models.", "Accuracy on later periods"],
    ["Weeks 9–14", "Experiment", "Randomize between business as usual, a conventional model and the graph-assisted approach.", "Incremental retained revenue"],
    ["Weeks 15–16", "Decide", "Review value, fairness, privacy and operations.", "Scale, refine or stop"],
  ];
  return [
    pageHead("Value & pilot", "Prove it on one cohort before scaling",
      "A proposed 16-week pilot. Start with annual renewals 30 days out, or subscribers who joined around a defined sports event."),
    h("ol", { class: "timeline" }, phases.map(([when, name, text, gate]) => h("li", { class: "card" },
      h("p", { class: "eyebrow" }, when), h("h3", {}, name), h("p", { class: "muted" }, text), h("p", {}, h("b", {}, "Gate: "), gate)))),
    calculator(),
    row(card("What we would need from you", null, h("ul", { class: "ticks" }, [
      "Subscription periods, plans and renewal events", "Payment attempts and mandate status", "Playback sessions with quality measures",
      "Content catalogue, rights and release calendar", "Consent, opt-out and age flags", "An agreed holdout that is never targeted",
    ].map((x) => h("li", {}, x)))),
    card("Today and planned", "What the demo does now, and what a pilot would still need.", table(["Capability", "Status"], [
      ["Knowledge graph, explanations and content impact", "In the demo"], ["Risk models with later-period tests", "In the demo (baseline)"],
      ["Next-step policy with holdout and consent", "In the demo"], ["Connectors to your systems", "Planned"], ["Sending through CRM and app channels", "Planned"],
      ["Timing and response (survival, uplift) models", "Planned"], ["History over time, households and devices in the graph", "Planned"],
      ["Sign-in, access control and monitoring", "Planned"]]))),
    h("section", { class: "cta" }, h("h2", {}, "See the whole journey once more"),
      h("p", { class: "muted" }, "From a subscriber's signals to a next step with guardrails."),
      h("a", { class: "button", href: "#graph" }, "Replay the live graph ›")),
  ];
}
