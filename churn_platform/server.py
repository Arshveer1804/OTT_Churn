"""Read-only local web platform. Binds to 127.0.0.1 only."""

import json
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

from . import config as cfg
from . import graph as kg
from . import warehouse

STATIC = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
}


ASSET_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
ASSET_NAME = re.compile(r"([a-z0-9_]+)\.(png|jpe?g|webp)")


class Platform:
    """Everything the API serves, loaded once from the last pipeline run."""

    def __init__(self, db_path, assets_dir=cfg.ASSETS_DIR):
        self.assets_dir = assets_dir
        if not db_path.exists():
            raise FileNotFoundError(f"{db_path} not found. Run: python3 -m churn_platform build")
        db = warehouse.connect(db_path, read_only=True)
        try:
            self.meta = {r["key"]: json.loads(r["value"]) for r in db.execute("SELECT * FROM meta")}
            self.scores = {r["user_id"]: json.loads(r["output"]) for r in db.execute("SELECT * FROM score")}
            if not self.scores:
                raise RuntimeError("The last run produced no scores. Check the data quality gates.")
            self.graph = kg.KnowledgeGraph.load(db)
        finally:
            db.close()
        self.as_of = cfg.day(self.meta["run"]["data_through"])
        self.ontology = cfg.load()["ontology"]

    def asset_files(self):
        """{name without extension: file name} for usable images, read on each call."""
        if not self.assets_dir.is_dir():
            return {}
        found = {}
        for path in sorted(self.assets_dir.iterdir()):
            match = ASSET_NAME.fullmatch(path.name)
            if match and path.is_file() and not path.is_symlink():
                found[match.group(1)] = path.name
        return found

    def asset(self, name):
        """(content type, bytes) for a listed image, otherwise None."""
        if name not in self.asset_files().values():
            return None
        return ASSET_TYPES[name.rsplit(".", 1)[1]], (self.assets_dir / name).read_bytes()

    def overview(self):
        scored = [s for s in self.scores.values() if s["status"] == "scored"]
        tally = lambda values: sorted(((v, values.count(v)) for v in set(values)), key=lambda kv: -kv[1])
        cohort = [s for s in self.scores.values() if s["cohort"]]
        node_types, relations = {}, {}
        for node in self.graph.nodes.values():
            node_types[node["type"]] = node_types.get(node["type"], 0) + 1
        for edge in self.graph.edges():
            relations[edge["relation"]] = relations.get(edge["relation"], 0) + 1
        return {
            "run": self.meta["run"], "gates": self.meta["gates"], "losses": self.meta["losses"],
            "counts": {
                "active": len(self.scores), "scored": len(scored),
                "cancel_pending": sum(s["status"] == "cancel_pending" for s in self.scores.values()),
                "flagged": sum(bool(s["reason_groups"]) for s in scored),
                "to_execute": sum(s["execute"] for s in self.scores.values())},
            "reasons": tally([r for s in scored for r in s["reason_groups"]]),
            "actions": tally([s["recommended_action"] for s in self.scores.values() if s["recommended_action"]]),
            "arms": tally([s["experiment_arm"] for s in self.scores.values()]),
            "cohort": {"accounts": len(cohort),
                       "holdout": sum(s["experiment_arm"] == "global_holdout" for s in cohort)},
            "graph": {"node_types": node_types, "relations": relations},
            "labels": {"reasons": self.ontology["reasons"],
                       "actions": {k: v["label"] for k, v in self.ontology["actions"].items()},
                       "constraints": self.ontology["constraints"]},
        }

    def accounts(self, reason=None, status=None, search=None, limit=50):
        found = [
            s for s in self.scores.values()
            if (not reason or reason in s["reason_groups"])
            and (not status or s["status"] == status)
            and (not search or search.lower() in s["user_id"])]
        found.sort(key=lambda s: -max(s["p_voluntary"] or 0, s["p_involuntary"] or 0))
        keys = ("user_id", "status", "period_end", "p_voluntary", "p_involuntary", "reason_groups",
                "recommended_action", "experiment_arm", "plan_id")
        return {"total": len(found), "accounts": [{k: s[k] for k in keys} for s in found[:limit]]}

    def account(self, user_id):
        if user_id not in self.scores:
            return None
        return {"score": self.scores[user_id], "graph": kg.account_view(self.graph, user_id)}

    def content(self):
        items = []
        for node in self.graph.of_type("content"):
            if node["props"]["kind"] == "library":
                continue
            live = [(a, b) for a, b, _ in node["props"]["windows"] if b >= self.as_of - kg.ENDED_WITHIN_DAYS]
            if not live:
                continue
            followers = sum(e["props"]["share"] >= kg.FOLLOW_SHARE
                            for e in self.graph.in_edges(node["id"], "WATCHED"))
            start, end = min(live)
            theme = (self.graph.first_target(node["id"], "IS_SPORT")
                     or self.graph.first_target(node["id"], "HAS_GENRE"))
            items.append({"id": node["id"], "title": node["label"], "kind": node["props"]["kind"],
                          "theme": theme.split(":", 1)[1] if theme else None,
                          "collection": node["props"]["collection"], "featured": node["props"]["featured"],
                          "on_air": start <= self.as_of, "starts": cfg.iso(start), "ends": cfg.iso(end),
                          "followers": followers})
        return sorted(items, key=lambda item: -item["followers"])

    def exposure(self, content_id):
        node = self.graph.nodes.get(content_id)
        if not node or node["type"] != "content":
            return None
        return dict(title=node["label"], **kg.exposure(self.graph, content_id, self.as_of))

    def route(self, path, query):
        """Return the JSON body for an API path, or None if it does not exist."""
        first = lambda key: query.get(key, [None])[0]
        if path == "/api/overview":
            return self.overview()
        if path == "/api/accounts":
            return self.accounts(first("reason"), first("status"), first("search"))
        if path == "/api/assets":
            return self.asset_files()
        if path == "/api/content":
            return self.content()
        if path == "/api/models":
            return self.meta["models"]
        if path == "/api/experiments":
            return self.meta["experiments"]
        if path.startswith("/api/account/"):
            return self.account(path[len("/api/account/"):])
        if path.startswith("/api/exposure/"):
            return self.exposure(path[len("/api/exposure/"):])
        return None


def make_handler(platform):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            # Reject other Host names so a web page cannot reach this server by DNS rebinding.
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            if host not in ("127.0.0.1", "localhost"):
                return self.reply(403, "text/plain", b"Forbidden")
            url = urlsplit(self.path)
            path = unquote(url.path)
            if path.startswith("/assets/"):
                found = platform.asset(path[len("/assets/"):])
                if found:
                    return self.reply(200, found[0], found[1])
            if path in STATIC:
                name, kind = STATIC[path]
                return self.reply(200, kind, (cfg.WEB_DIR / name).read_bytes())
            body = platform.route(path, parse_qs(url.query))
            if body is None:
                return self.reply(404, "application/json", b'{"error": "not found"}')
            return self.reply(200, "application/json", json.dumps(body).encode("utf-8"))

        def reply(self, status, kind, body):
            self.send_response(status)
            binary = kind.startswith("image/")
            self.send_header("Content-Type", kind if binary else f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, template, *args):
            pass

    return Handler


def serve(db_path, port):
    platform = Platform(db_path)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(platform))
    print(f"Serving on http://127.0.0.1:{port}  (Ctrl-C to stop)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
