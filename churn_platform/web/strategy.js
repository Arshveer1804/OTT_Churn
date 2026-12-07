"use strict";
// The four business questions: market context, content, monetisation, acquisition and the retention hub.
// Everything comes from /api/strategy, built in strategy.py from the simulated panel.

let strategyData = null;
const strategy = async () => (strategyData ||= await api("/api/strategy"));
const crore = (v, digits = 0) => (v === null || v === undefined ? "–" : `₹${Number(v).toLocaleString("en-IN", { maximumFractionDigits: digits })} cr`);
const millions = (v) => `${(v / 1e6).toFixed(1)} million`;
const source = (label, url) => (url ? h("a", { href: url, target: "_blank", rel: "noopener" }, label) : label);
const synthetic = () => h("p", { class: "note" }, h("b", {}, "Simulated. "),
  "Figures below come from a synthetic panel weighted up to Sony LIV scale. Costs, CPMs and partner shares are assumptions, not company data.");

function method(title, text, cites) {
  return h("details", { class: "method" }, h("summary", {}, title), h("p", {}, text),
    cites && h("p", { class: "muted" }, "Published methods: ", cites));
}

function scaleCard(sc) {
  const gap = sc.paid_revenue_12m_cr / sc.spni_subscription_income_cr.value - 1;
  return card("At Sony LIV scale: how the panel is weighted",
    "Like an audience panel: each synthetic person stands for many real ones. The weights are the only link between the simulation and the real business.",
    table(["", "Sample", "Reference size", "Weight", "Basis"], [
      ["Paid subscribers", whole(sc.paid_sample), whole(sc.paid_reference.value), `× ${whole(Math.round(sc.paid_weight))}`,
        source(sc.paid_reference.basis, sc.paid_reference.source)],
      ["Free viewers active last month", whole(sc.free_sample), whole(sc.free_reference.value), `× ${whole(Math.round(sc.free_weight))}`,
        sc.free_reference.basis]]),
    h("h3", {}, "Calibration check"),
    table(["Measure", "Simulated at scale", "Reported", "Gap"], [
      ["Subscription revenue, last 12 months", crore(sc.paid_revenue_12m_cr), source(`${crore(sc.spni_subscription_income_cr.value)} (SPNI FY26, TV and digital)`,
        sc.spni_subscription_income_cr.source), pct(gap)],
      ["Free-tier ad revenue, last 12 months", crore(sc.free_ad_revenue_12m_cr), "Not reported separately", "–"]]),
    h("p", { class: "muted" }, `Billing mix assumed: ${Object.entries(sc.billing_mix).map(([k, v]) => `${words(k)} ${v}%`).join(", ")}. `,
      `Share of the list price that reaches Sony LIV: ${Object.entries(sc.partner_realisation).map(([k, v]) => `${words(k)} ${pct(v, 0)}`).join(", ")}. `,
      "SPNI's reported figure includes TV subscription income, so a close match means the assumptions are in a plausible range, not that they are right."));
}

// ---------- Market ----------
async function marketPage() {
  const data = await strategy(), m = data.market;
  const calibration = scaleCard(data.scale);
  const groups = [...new Set(m.facts.map((f) => f.group))];
  return [
    pageHead("Market · public facts", "A big market, a crowded field, and demand that comes in waves",
      `What is publicly known as of ${m.as_of}. Every figure on this page links to its source. Nothing on this page is simulated.`),
    groups.map((g) => card(g, null, h("div", { class: "tiles" }, m.facts.filter((f) => f.group === g).map((f) =>
      h("div", { class: "card tile" }, h("span", {}, f.label), h("b", {}, f.value), h("small", {}, f.note, " · ", source(f.source, f.url))))))),
    card("Partnerships and rights: what they change", "Each deal changes who the customer is, who bills them and what each one is worth.",
      h("ol", { class: "timeline wide" }, m.partnerships.map((p) => h("li", { class: "card" },
        h("p", { class: "eyebrow" }, p.date), h("h3", {}, p.title), h("p", { class: "muted" }, p.detail),
        h("p", {}, h("b", {}, "So what: "), p.implication), h("p", { class: "muted" }, source("Source", p.url)))))),
    row(card("What viewers complain about", "Themes in public app-store reviews and coverage, with the lever each one points to.",
      table(["Theme", "What people say", "Lever"], m.reviews.map((r) => [h("b", {}, r.theme), r.detail, h("span", {}, r.lever, " ", source("›", r.url))]))),
    card(`On the home page, ${m.site.date}`, m.site.note,
      table(["Rail", "What it showed"], m.site.rails.map(([a, b]) => [h("b", {}, a), b])),
      h("h3", {}, "What it tells us"), h("ul", { class: "ticks" }, m.site.observations.map((o) => h("li", {}, o))))),
    calibration,
    card("Published methods behind the analysis", null, table(["Reference", "Used for"], m.research.map((r) => [r.cite, r.use]))),
    h("section", { class: "cta" }, h("h2", {}, "So what"),
      h("p", { class: "lead" }, "Sony LIV's demand follows the sports calendar, it is regional, and it is split between a free tier with ads and a paid tier. More and more of it is billed by partners. Averages hide all of that, so decisions have to be made per title, per segment and per channel."),
      h("a", { class: "button", href: "#programming" }, "Question 1: content ›")),
  ];
}

// ---------- Content ----------
const signedPct = (v) => (v === null || v === undefined ? "–" : (v > 0 ? "+" : "") + pct(v));
const titleTable = (list) => table(["Title", "Type", "Hold", "Pull", "Ads", "Cost", "Contribution", "Joins it drove", "Retention lift", "Decision", "Why"],
  list.map((t) => [h("a", { href: `#content/${t.id}` }, t.title), `${t.origin}${t.language ? ` · ${t.language}` : ""}`,
          num(t.subscription_revenue_cr, 0), num(t.acquisition_revenue_cr, 0), num(t.ad_revenue_cr, 0), `${num(t.cost_cr, 0)}`,
          h("b", {}, num(t.contribution_cr, 0)), pct(t.signup_share), signedPct(t.retention_lift), recPill(t.recommendation), h("small", {}, t.why)]));
const REC_TONE = {
  "Renew": "ok", "Renew and bridge": "ok", "Commission next season": "ok", "Acquire more like this": "ok", "Keep": "plain",
  "Sell sponsorship": "focus", "Keep as free funnel": "focus", "Promote harder": "focus", "Plan the spike": "focus", "Plan the launch": "focus",
  "Too early to judge": "plain", "Off air: decide on a season": "plain", "Renegotiate": "warning", "Pay less for this type": "warning", "Rethink": "warning", "Review cost": "warning",
};
const recPill = (r) => h("span", { class: `pill rec ${REC_TONE[r] || "plain"}` }, r);

async function programmingPage(params = "") {
  const data = await strategy(), c = data.content, titles = c.titles;
  const chosen = new URLSearchParams(params).get("rec") || "";
  const counts = {};
  titles.forEach((t) => { counts[t.recommendation] = (counts[t.recommendation] || 0) + 1; });
  const judged = titles.filter((t) => !t.too_early && !t.upcoming);
  const top = judged.filter((t) => t.kind !== "library").sort((a, b) => b.contribution_cr - a.contribution_cr).slice(0, 12);
  const pullers = judged.filter((t) => t.justified_by === "pull" && t.kind === "series");
  const picked = chosen ? titles.filter((t) => t.recommendation === chosen) : titles;
  const shown = picked.filter((t) => t.kind !== "library"), libraries = picked.filter((t) => t.kind === "library");
  const sum = (list, key) => list.reduce((a, t) => a + (t[key] || 0), 0);
  return [
    pageHead("Question 1 · Content", "What should Sony LIV acquire, commission and promote?",
      "Every title is judged twice. Hold: the share of subscription revenue that follows its viewing. Pull: revenue from people who joined or upgraded because of it. Ad revenue is added and an assumed cost is subtracted. A title can be strong at one and weak at the other."),
    synthetic(),
    tiles([["Subscription revenue attributed", crore(c.totals.subscription_revenue_cr), "last 12 months, at scale"],
      ["Ad revenue attributed", crore(c.totals.ad_revenue_cr), "free tier plus ads in premium sport and reality"],
      ["Assumed content cost", crore(c.totals.cost_cr), "digital share of rights and production"],
      ["Titles judged", `${judged.length} of ${titles.length}`, "new and upcoming titles wait for 60 days of data"]]),
    row(card("Biggest contributors", "Contribution after assumed cost, using whichever of hold or pull is larger.",
      bars(top.map((t) => [t.title, Math.max(0, t.contribution_cr)]), (v) => crore(v))),
    card("Decisions at a glance", "Select one to filter the table.", h("div", { class: "chips" },
      h("a", { class: "chip-link", href: "#programming", "aria-current": chosen ? null : "true" }, "All ", h("b", {}, titles.length)),
      Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([r, n]) =>
        h("a", { class: "chip-link", href: `#programming?rec=${encodeURIComponent(r)}`, "aria-current": r === chosen ? "true" : null }, r, " ", h("b", {}, n)))),
      pullers.length > 0 && h("p", { class: "muted" }, h("b", {}, "Pull beats hold for: "),
        pullers.map((t) => t.title).join(", "), ". People join for these series and then watch other things; judged on viewing alone they would look weaker than they are."))),
    card(chosen ? `Titles: ${chosen}` : "Every title, with its decision", "Revenue in ₹ crore over the last 12 months, at scale. Retention lift compares followers' renewal with the base rate. It is a correlation, not an effect.",
      titleTable(shown),
      libraries.length > 0 && h("details", {}, h("summary", {}, `Film, documentary and kids libraries (${libraries.length}): ${crore(sum(libraries, "contribution_cr"))} contribution together`),
        titleTable(libraries))),
    row(card("The rules behind each decision", null, table(["Decision", "When"], [
      ["Renew", "Sports rights that cover their cost or are a main reason people join"],
      ["Renew and bridge", "Worth renewing, but followers drop away after it ends: plan the next title for them before the final"],
      ["Commission next season", "An original whose followers renew above the base rate, or that brings in at least 3% of joins"],
      ["Sell sponsorship", "Free TV shows that earn mostly from ads: sell title sponsorship as well as CPM"],
      ["Pay less for this type", "Licensed films that do not cover their fee; bid lower for similar titles"],
      ["Rethink", "Originals that do not cover their cost on either hold or pull"],
      ["Too early / Plan the launch / Plan the spike", "New, returning or upcoming titles: plan promotion and capacity, judge after 60 days"],
      ["Off air: decide on a season", "Did not air in the last 12 months, so it is neither charged nor judged on this year's numbers"]])),
    method("How the money is attributed", "Hold: each paid subscriber's realised revenue is split across titles by share of viewing minutes. Pull: the revenue of people whose sign-up or upgrade followed a title is credited to that title. Ads: impressions × fill × CPM by genre. Contribution = the larger of hold or pull + ads − cost, where a season's cost is charged only if it aired in the 12-month window. Hold and pull overlap, so do not add them together. Retention lift is observational: test it with a holdout before using it to set a rights bid.",
      "Gomez-Uribe and Hunt (2015) on valuing recommendations; Ascarza (2018) on testing before targeting.")),
    h("p", {}, h("a", { href: "#content" }, "See what happens to followers when a tournament ends ›")),
  ];
}

// ---------- Monetisation ----------
async function monetisePage() {
  const data = await strategy(), m = data.monetisation, ltv = data.ltv, model = m.model.test;
  const best = m.segments.reduce((a, b) => (b.net_value_cr > a.net_value_cr ? b : a));
  const planRows = ltv.by_plan.map((p) => [planLabel(p.name), whole(p.accounts), pct(p.retention), rupees(p.ltv12), rupees(p.ltv36), rupees(m.plan_value[p.name])]);
  return [
    pageHead("Question 2 · Monetisation", "Who should see ads, who should be asked to pay, and what is each worth?",
      "A free viewer earns a few rupees a month in ads. A paying subscriber is worth far more, but only if they would really pay. The answer depends on who the viewer is and what is on the calendar next month."),
    synthetic(),
    tiles([["Free viewers active last month", millions(m.active_free_now), "at scale (assumed 50 million reference)"],
      ["Ad revenue per active free viewer", `${rupees(m.avod_monthly_per_active)} a month`, "CPM by genre × ads per hour × fill"],
      ["Value of a new paid subscriber", `${rupees(m.svod_value_by_device.mobile)}–${rupees(m.svod_value_by_device.other)}`, "mobile to TV, 36 months, after partner share"],
      ["Upgrades last month", whole(Math.round(m.upgrades_last_month)), "free to paid, at scale"]]),
    card("What to do with each free viewer", `Segments come from the upgrade model's score, device and ad value. Net value = expected subscription value gained − ad value put at risk, over 12 months. The biggest pool: “${best.name}”.`,
      table(["Segment", "Viewers", "Share", "Chance of upgrading next month", "Expected upgrades", "Ad value per viewer (12m)", "Net value"],
        m.segments.map((g) => [h("b", {}, g.name), millions(g.viewers), pct(g.share), pct(g.mean_p, 2), whole(Math.round(g.expected_upgrades)),
          rupees(g.avod12_per_viewer), crore(g.net_value_cr)])),
      h("p", { class: "muted" }, `Sponsorship floor: viewers whose 12-month ad value is above ${rupees(m.sponsor_line)} are worth more to sponsors than to the paywall unless their upgrade chance is high.`)),
    row(card("Upgrade chance by score decile", "The model ranks free viewers; decile 1 is the most likely to pay next month.",
      columns({ data: m.deciles, parts: (d) => [d.mean_p], name: (d) => d.decile, label: "Upgrade chance by decile",
        tooltip: (d) => `Decile ${d.decile}: ${pct(d.mean_p, 2)} upgrade chance, ${rupees(d.avod12)} ad value over 12 months`, format: (v) => pct(v, 0), height: 200 })),
    card("Upgrade model, tested on later months", `Trained on months up to ${m.model.trained_through}, tested on later months it never saw.`,
      table(["Measure", "Value"], [["Rows tested", whole(model.rows)], ["Monthly upgrade rate", pct(model.base_rate, 2)], ["ROC-AUC", num(model.roc_auc)],
        ["Top-decile lift", `${num(model.top_decile_lift, 1)}×`], ["Upgraders caught in top 10%", pct(model.top_decile_recall)]]),
      h("h3", {}, "What moves the score"), bars(m.model.drivers.filter((d) => d.weight > 0).map((d) => [words(d.feature), d.weight]), (v) => num(v, 2)))),
    row(card("Lifetime value by plan", "Realised revenue per period × expected paid periods, from observed renewal rates.",
      table(["Plan", "Panel accounts", "Renewal rate", "LTV 12 months", "LTV 36 months", "Free-to-paid upgrader, billed direct"], planRows)),
    card("Lifetime value by who bills", "A telco bundle subscriber renews as often as a direct one but brings in a fraction of the revenue.",
      table(["Billed by", "Panel accounts", "Renewal rate", "LTV 12 months", "LTV 36 months"],
        ltv.by_owner.map((o) => [capital(words(o.name)), whole(o.accounts), pct(o.retention), rupees(o.ltv12), rupees(o.ltv36)])))),
    row(card("The rule we would run", null, h("ul", { class: "ticks" }, [
      "Show the paywall when predicted subscription value gained is larger than the ad value put at risk.",
      "Time the ask: the strongest signal is the viewer's sport going live next month, and a premium title in their language.",
      "Offer the mobile plan to mobile-first, price-sensitive viewers instead of premium.",
      "Keep low-propensity, high-attention viewers on ads, and sell title sponsorship around them.",
      "Test ad load on paid plans: viewers complain about it, and its churn cost is unknown.",
    ].map((x) => h("li", {}, x)))),
    method("How the values are calculated", "AVOD value = ad revenue per active month × expected active months (persistence by viewing band). SVOD value = realised revenue per period × the sum of expected retention (a geometric series from observed renewal rates). Upgrade propensity is a logistic regression on this month's behaviour and next month's calendar. The upgrade drivers were planted in the simulation, so the model finding them shows the method works, not that they hold for Sony LIV.",
      "Fader and Hardie (2007); Gupta et al. (2006).")),
  ];
}

// ---------- Acquisition ----------
async function acquirePage() {
  const data = await strategy(), channels = [...data.acquisition_value].sort((a, b) => b.ltv_cac - a.ltv_cac);
  const paid = channels.filter((c) => c.ltv_cac !== null), best = paid[0], worst = paid[paid.length - 1];
  return [
    pageHead("Question 3 · Acquisition", "Which channels bring people who stay and pay?",
      "Cost per sign-up is the wrong scoreboard. What matters is value per account: what each channel's subscribers have paid so far plus what they are expected to pay, set against what it cost to win them."),
    synthetic(),
    tiles([["Best value for money", best.label, `LTV/CAC ${num(best.ltv_cac, 1)}`], ["Weakest", worst.label, `LTV/CAC ${num(worst.ltv_cac, 1)}`],
      ["Channels compared", channels.length, "organic has no spend, so no LTV/CAC"]]),
    card("Value per acquired account, by channel", "Realised revenue to date plus expected future revenue, after partner share. LTV/CAC above 3 is usually treated as healthy.",
      bars(channels.filter((c) => c.ltv_cac !== null).map((c) => [c.label, c.ltv_cac]), (v) => `${num(v, 1)}×`),
      table(["Channel", "Accounts at scale", "Revenue so far", "Expected next 12 months", "Value per account", "CAC", "LTV/CAC"],
        channels.map((c) => [c.label, millions(c.acquired), rupees(c.realised), rupees(c.expected), h("b", {}, rupees(c.value)),
          c.cac === null ? "–" : rupees(c.cac), c.ltv_cac === null ? "–" : `${num(c.ltv_cac, 1)}×`]))),
    card("Spend, attribution and payback", "From the acquisition data in the panel.", acquisitionTable()),
    row(card("The rule we would run", null, h("ul", { class: "ticks" }, [
      "Move budget toward channels whose LTV/CAC is high and stable across cohorts.",
      "Price partner deals on realised revenue per subscriber, not on headline reach.",
      "Before scaling any channel, run a geo holdout or a ghost-ad test: attribution alone overstates paid media.",
      "Buy around fixtures: acquisition is cheapest just before a sport goes live.",
    ].map((x) => h("li", {}, x)))),
    method("Why attribution is not enough", "First-touch, last-touch and linear attribution split credit for sign-ups that may have happened anyway. Large field experiments found observational methods often overstate advertising effects, sometimes several times over. Incrementality has to be measured with randomized holdouts or geo experiments.",
      "Gordon et al. (2019); Lewis and Rao (2015).")),
  ];
}

// ---------- Retention hub ----------
async function retainPage() {
  const k = state.overview.counts, experiments = await api("/api/experiments");
  return [
    pageHead("Question 4 · Retention", "Who is about to leave, why, and what will keep them?",
      "This is the part built end to end: separate models for choosing to leave and for failed payments, reasons drawn from the knowledge graph, one next step per subscriber, and randomized control groups to prove what works."),
    synthetic(),
    tiles([["Renewals scored", whole(k.scored)], ["Flagged at risk", whole(k.flagged)], ["Active subscribers in the sample", whole(k.active)]]),
    features([
      ["data", "Cockpit", "Losses by month, reason and plan. Where the problem is today.", h("a", { href: "#cockpit" }, "Open the cockpit ›")],
      ["predict", "Predictive analytics", "Who is likely to leave at the next renewal, and how sure the model is.", h("a", { href: "#predict" }, "See the predictions ›")],
      ["graph", "Live graph", "Follow one subscriber from signals to a reason and a next step.", h("a", { href: "#graph" }, "Watch it work ›")],
      ["act", "At-risk customers", "The work queue, with the step and the guardrails for each person.", h("a", { href: "#customers" }, "See the queue ›")],
      ["prove", "Insights", "What this run is telling you, written from scores, graph and tests.", h("a", { href: "#insights" }, "Read the insights ›")],
      ["cricket", "When a title ends", "What a tournament or season ending does to its followers, and what to offer them next.", h("a", { href: "#content" }, "See content impact ›")],
    ], "features three"),
    card("Randomized content-recommendation test", "Treatment minus control loss rate, with 95% intervals. Effects were planted in the simulation.",
      effectChart(experiments), table(["Segment", "Acted on", "Left alone", "Difference in loss", "Verdict"], experiments.map((r) => [capital(words(r.segment)),
        `${pct(r.treatment_loss)} of ${whole(r.treatment_n)}`, `${pct(r.control_loss)} of ${whole(r.control_n)}`, pct(r.difference), r.verdict]))),
    card("Retention KPIs", "Measures from the ontology research that this simulation computes.", retentionKpiTable()),
    row(card("The rule we would run", null, h("ul", { class: "ticks" }, [
      "Fix payment and playback problems first. They are not a choice to leave.",
      "Bridge sports-led viewers to the next fixture before the current one ends.",
      "Contact by persuadability, not by risk. Leave alone those the test shows are harmed by contact.",
      "Keep a global holdout that is never targeted, so every claim has a control group.",
    ].map((x) => h("li", {}, x)))),
    method("Why risk is not the target", "The customers most likely to leave are often not the ones a contact can change. Rank by the expected effect of the action (uplift), and check the effect with randomized control groups.",
      "Ascarza (2018); Lemmens and Gupta (2020); Radcliffe and Surry (2011).")),
  ];
}
