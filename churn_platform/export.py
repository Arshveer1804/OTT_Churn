"""Write the web demo as static files, for hosts that cannot run the Python server.

Every answer the pages can ask for is saved as JSON under <out>/data. Local
brand assets are never exported.
"""

import json
import re
import shutil

from . import config as cfg
from . import server

MARKER = ".churngraph-export"


def data_name(route):
    """File name for an API route; the same rule is applied in web/ui.js."""
    return re.sub(r"[^A-Za-z0-9_/-]", "_", route) + ".json"


def export(platform, out):
    """Create the static site in `out` and return the number of data files."""
    if out.exists():
        # Only ever replace a folder that an earlier export created.
        if not (out / MARKER).is_file():
            raise RuntimeError(f"{out} exists and was not created by export. Choose another folder.")
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARKER).write_text("Generated folder; safe to delete.\n", encoding="utf-8")

    for name, _ in server.STATIC.values():
        text = (cfg.WEB_DIR / name).read_text(encoding="utf-8")
        if name == "index.html":
            text = text.replace('<html lang="en">', '<html lang="en" data-static>', 1)
        (out / name).write_text(text, encoding="utf-8")

    written = []

    def save(route, body):
        path = out / "data" / data_name(route)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(body, separators=(",", ":")), encoding="utf-8")
        written.append(route)

    dashboard, tour = platform.dashboard(), platform.tour()
    queue = platform.customers(limit=None)
    save("overview", platform.overview())
    save("dashboard", dashboard)
    save("cockpit", platform.meta["cockpit"])
    save("predict", platform.predict())
    save("tour", tour)
    save("content", platform.content())
    save("customers", queue)  # the browser applies the filters
    save("models", platform.meta["models"])
    save("strategy", platform.meta["strategy"])
    save("experiments", platform.meta["experiments"])
    save("assets", {})

    # Subscriber pages are written only for those some page links to.
    linked = {item["user_id"] for item in queue["customers"] + dashboard["priority"] + tour}
    for node in platform.graph.of_type("content"):
        exposure = platform.exposure(node["id"])
        network = platform.network(node["id"])
        save(f"exposure/{node['id']}", exposure)
        save(f"network/{node['id']}", network)
        linked.update(item["user_id"] for item in exposure["top_accounts"] + network["followers"])
    for user_id in sorted(linked):
        save(f"account/{user_id}", platform.account(user_id))
    return len(written)
