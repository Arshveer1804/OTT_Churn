"use strict";
// Routing and the storyline order.

const STORY = [
  ["home", "Home"], ["market", "Market"], ["ontology", "Ontology"], ["programming", "Content"], ["monetise", "Monetisation"],
  ["acquire", "Acquisition"], ["retain", "Retention"], ["cockpit", "Cockpit"], ["predict", "Predictive analytics"], ["graph", "Live graph"],
  ["customers", "At-risk customers"], ["insights", "Insights"], ["content", "Content impact"], ["how", "How it works"],
  ["proof", "Evidence"], ["pilot", "Value & pilot"],
];
// Pages without their own nav link light up their section's link.
const NAV_GROUP = { cockpit: "retain", predict: "retain", graph: "retain", customers: "retain", insights: "retain", content: "programming", how: "proof" };
const ALIASES = { overview: "cockpit", dashboard: "cockpit", accounts: "customers", account: "customer", models: "proof" };
let visit = 0, current = "home";

async function route() {
  const [path, params = ""] = location.hash.slice(1).split("?");
  if (path === "view") return view.focus(); // the skip link
  let [page = "home", id] = path.split("/");
  page = ALIASES[page] || page || "home";
  const pages = {
    home: homePage, market: marketPage, programming: () => programmingPage(params), monetise: monetisePage, acquire: acquirePage, retain: retainPage,
    how: howPage, ontology: ontologyPage, cockpit: () => cockpitPage(id), predict: predictPage, graph: () => graphPage(id),
    customers: () => customersPage(params), customer: () => customerPage(id), insights: insightsPage,
    content: () => contentPage(id), proof: proofPage, pilot: pilotPage,
  };
  if (!pages[page]) page = "home";
  current = page === "customer" ? "customers" : page;
  const mine = ++visit;
  state.cleanup.splice(0).forEach((stop) => stop());
  document.querySelectorAll("nav a").forEach((a) =>
    a.hash === `#${NAV_GROUP[current] || current}` ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  tip.hidden = true;
  try {
    const content = await pages[page]();
    if (mine !== visit) return; // a newer page was requested while this one loaded
    view.className = `page-${page}`;
    view.replaceChildren(...[content].flat(Infinity).filter(Boolean));
    const index = STORY.findIndex(([key]) => key === current);
    const following = STORY[index + 1];
    document.getElementById("next").replaceChildren(...(following
      ? [h("a", { href: `#${following[0]}` }, h("span", {}, "Next in the story"), h("b", {}, `${following[1]} ›`))] : []));
    if (page === "content" && id) document.getElementById("impact").scrollIntoView();
    else window.scrollTo({ top: 0, behavior: "instant" });
    document.querySelector('nav a[aria-current="page"]')?.scrollIntoView({ block: "nearest", inline: "nearest" });
  } catch (error) {
    if (mine === visit) view.replaceChildren(card("Could not load this page", error.message));
  }
}

// Left and right arrow keys move through the story when presenting.
window.addEventListener("keydown", (e) => {
  if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  if (e.target instanceof Element && e.target.closest("input, select, textarea, .scroll")) return;
  const step = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
  const next = step && STORY[STORY.findIndex(([key]) => key === current) + step];
  if (next) location.hash = `#${next[0]}`;
});

function showClientLogo() {
  if (!state.assets.logo) return;
  document.getElementById("client").replaceChildren(h("small", {}, "Prepared for"),
    h("img", { src: `/assets/${state.assets.logo}`, alt: "Client logo supplied on this computer" }));
}

Promise.all([api("/api/overview"), api("/api/assets")]).then(([data, files]) => {
  state.overview = data;
  state.assets = files;
  showClientLogo();
  document.getElementById("run").textContent =
    `Data through ${data.run.data_through} · model ${data.run.versions.model} · policy ${data.run.versions.policy}`;
  window.addEventListener("hashchange", route);
  route();
}).catch((error) => view.replaceChildren(card("Could not load the platform", error.message)));
