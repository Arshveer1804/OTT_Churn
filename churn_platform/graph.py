"""A small property graph and the traversals the platform relies on.

Node ids are "<type>:<key>". The same content traversals serve model features
(for historical snapshots) and the live platform.
"""

import json

from . import config as cfg

ENDING_WITHIN_DAYS = 30
ENDED_WITHIN_DAYS = 21
FOLLOW_SHARE = 0.20


class KnowledgeGraph:
    def __init__(self):
        self.nodes = {}
        self._out = {}
        self._in = {}

    def add_node(self, node_id, label, **props):
        node = self.nodes.setdefault(
            node_id, {"id": node_id, "type": node_id.split(":", 1)[0], "label": label, "props": {}})
        node["label"] = label
        node["props"].update(props)
        return node_id

    def add_edge(self, source, relation, target, **props):
        for node_id in (source, target):
            if node_id not in self.nodes:
                raise KeyError(f"Unknown node {node_id}")
        edge = {"source": source, "relation": relation, "target": target, "props": props}
        self._out.setdefault(source, []).append(edge)
        self._in.setdefault(target, []).append(edge)

    def out_edges(self, node_id, relation=None):
        return [e for e in self._out.get(node_id, ()) if relation in (None, e["relation"])]

    def in_edges(self, node_id, relation=None):
        return [e for e in self._in.get(node_id, ()) if relation in (None, e["relation"])]

    def of_type(self, node_type):
        return [n for n in self.nodes.values() if n["type"] == node_type]

    def first_target(self, node_id, relation):
        edges = self.out_edges(node_id, relation)
        return edges[0]["target"] if edges else None

    def edges(self):
        return (e for group in self._out.values() for e in group)

    def save(self, db):
        db.executescript("""
            DROP TABLE IF EXISTS kg_node; DROP TABLE IF EXISTS kg_edge;
            CREATE TABLE kg_node (id TEXT PRIMARY KEY, type TEXT, label TEXT, props TEXT);
            CREATE TABLE kg_edge (source TEXT, relation TEXT, target TEXT, props TEXT);
            CREATE INDEX ix_kg_source ON kg_edge(source);
            CREATE INDEX ix_kg_target ON kg_edge(target);""")
        db.executemany("INSERT INTO kg_node VALUES (?,?,?,?)", [
            (n["id"], n["type"], n["label"], json.dumps(n["props"])) for n in self.nodes.values()])
        db.executemany("INSERT INTO kg_edge VALUES (?,?,?,?)", [
            (e["source"], e["relation"], e["target"], json.dumps(e["props"])) for e in self.edges()])

    @classmethod
    def load(cls, db):
        graph = cls()
        for row in db.execute("SELECT id, label, props FROM kg_node"):
            graph.add_node(row[0], row[1], **json.loads(row[2]))
        for row in db.execute("SELECT source, relation, target, props FROM kg_edge"):
            graph.add_edge(row[0], row[1], row[2], **json.loads(row[3]))
        return graph


def build_catalogue(db):
    """Content, sport, genre and language nodes with their calendar windows."""
    graph = KnowledgeGraph()
    windows = {}
    for row in db.execute("SELECT content_id, start_date, end_date, rights_flag FROM content_calendar ORDER BY start_date"):
        windows.setdefault(row[0], []).append([row[1], row[2], row[3]])
    for row in db.execute("""SELECT content_id, type, title, genre, language, sport, collection, featured
            FROM dim_content"""):
        cid, kind, title, genre, language, sport, collection, featured = tuple(row)
        node = graph.add_node(f"content:{cid}", title, kind=kind, windows=windows.get(cid, []),
                              collection=collection, featured=bool(featured))
        for node_type, value, relation in (
                ("genre", genre, "HAS_GENRE"), ("language", language, "IN_LANGUAGE"), ("sport", sport, "IS_SPORT")):
            if value:
                target = graph.add_node(f"{node_type}:{value}", value)
                graph.add_edge(node, relation, target)
    return graph


def followed_ending(graph, shares, as_of):
    """Followed titles whose run ends soon, or ended recently with no quick return.

    `shares` maps content node id to share of recent minutes. Returns a list of
    (content_id, days_until_end); negative days mean it already ended.
    """
    found = []
    for content_id, share in shares.items():
        if share < FOLLOW_SHARE or graph.nodes[content_id]["props"]["kind"] == "film":
            continue
        for start, end, _ in graph.nodes[content_id]["props"]["windows"]:
            days = end - as_of
            if start > as_of or not -ENDED_WITHIN_DAYS <= days <= ENDING_WITHIN_DAYS:
                continue
            returns = any(end < other <= end + ENDED_WITHIN_DAYS
                          for other, _, _ in graph.nodes[content_id]["props"]["windows"])
            if not returns:
                found.append((content_id, days))
    return sorted(found, key=lambda item: -shares[item[0]])


def interest(graph, shares, content_id, language):
    """Score one candidate title and return the graph path that justifies it."""
    sport = graph.first_target(content_id, "IS_SPORT")
    if sport:
        related = [(share, c) for c, share in shares.items() if graph.first_target(c, "IS_SPORT") == sport]
        total = sum(share for share, _ in related)
        if not related:
            return 0.0, []
        via = max(related)[1]
        path = [via, "IS_SPORT", sport] + (["IS_SPORT", content_id] if via != content_id else [])
        return total, path
    title_language = graph.first_target(content_id, "IN_LANGUAGE")
    match = 1.0 if title_language == f"language:{language}" else 0.4 if title_language == "language:Hindi" else 0.0
    if not match:
        return 0.0, []
    genre = graph.first_target(content_id, "HAS_GENRE")
    own = shares.get(content_id, 0.0)
    watched_series = sum(s for c, s in shares.items() if graph.nodes[c]["props"]["kind"] == "series")
    score = match * (0.15 + 0.5 * watched_series + own)
    path = [title_language, "IN_LANGUAGE", content_id, "HAS_GENRE", genre]
    return score, path


def content_bridge(graph, shares, language, as_of, exclude=()):
    """Best title that keeps running after the followed ones end, or None."""
    ending = [c for c, _ in followed_ending(graph, shares, as_of)]
    best = None
    for node in graph.of_type("content"):
        content_id = node["id"]
        if node["props"]["kind"] == "library" or content_id in exclude or content_id in ending:
            continue
        # On air or starting within 30 days, and still running past the 30-day renewal horizon.
        upcoming = [(a, b) for a, b, rights in node["props"]["windows"]
                    if rights and a <= as_of + 30 and b >= as_of + 30]
        if not upcoming:
            continue
        score, path = interest(graph, shares, content_id, language)
        if score >= 0.15 and (best is None or score > best["score"]):
            start, end = min(upcoming)
            best = {"content_id": content_id, "title": node["label"], "score": round(score, 3),
                    "starts": cfg.iso(start), "ends": cfg.iso(end), "path": path}
    return best


def add_ontology(graph, ontology):
    """Reason, signal, action, constraint and metric nodes with their links."""
    for key, label in ontology["reasons"].items():
        graph.add_node(f"reason:{key}", label)
    for key, spec in ontology["signals"].items():
        graph.add_node(f"signal:{key}", spec["label"], features=spec["features"])
        graph.add_edge(f"signal:{key}", "INDICATES", f"reason:{spec['reason']}")
    for key, label in ontology["constraints"].items():
        graph.add_node(f"constraint:{key}", label)
    for key, label in ontology["metrics"].items():
        graph.add_node(f"metric:{key}", label)
    for key, spec in ontology["actions"].items():
        action = graph.add_node(f"action:{key}", spec["label"], kind=spec["kind"])
        if spec["reason"]:
            graph.add_edge(f"reason:{spec['reason']}", "ADDRESSED_BY", action)
        graph.add_edge(action, "SUBJECT_TO", "constraint:global_holdout")
        if spec["kind"] in ("message", "offer"):
            for limit in ("consent", "adults_only", "contact_limit", "no_open_complaint"):
                graph.add_edge(action, "SUBJECT_TO", f"constraint:{limit}")
        else:
            graph.add_edge(action, "SUBJECT_TO", "constraint:adults_only")
        if spec["kind"] == "offer":
            graph.add_edge(action, "SUBJECT_TO", "constraint:no_discounts")
        loss = "involuntary_loss" if key == "payment_fix_link" else "voluntary_loss"
        for metric in (loss, "incremental_net_revenue", "opt_outs"):
            graph.add_edge(action, "MEASURED_BY", f"metric:{metric}")


def account_view(graph, user_id):
    """The nodes and edges that explain one account, for display."""
    root = f"account:{user_id}"
    if root not in graph.nodes:
        return None
    edges = list(graph.out_edges(root))
    for edge in list(edges):
        target = edge["target"]
        if edge["relation"] == "EXHIBITS":
            edges += graph.out_edges(target, "INDICATES")
        elif edge["relation"] == "WATCHED":
            edges += graph.out_edges(target, "IS_SPORT")
        elif edge["relation"] == "ACQUIRED_THROUGH":
            edges += graph.out_edges(target)
    reasons = {e["target"] for e in edges if e["relation"] in ("AT_RISK_FOR", "INDICATES")}
    actions = {e["target"] for e in edges if e["relation"] == "RECOMMENDED"}
    for reason in sorted(reasons):
        edges += [e for e in graph.out_edges(reason, "ADDRESSED_BY") if e["target"] in actions]
    for action in sorted(actions):
        edges += graph.out_edges(action, "SUBJECT_TO")
    unique = {(e["source"], e["relation"], e["target"]): e for e in edges}
    used = {root} | {e["source"] for e in unique.values()} | {e["target"] for e in unique.values()}
    return {"root": root, "nodes": [graph.nodes[n] for n in sorted(used)], "edges": list(unique.values())}


def exposure(graph, content_id, as_of):
    """Accounts that depend on a title, and what they have left without it."""
    accounts, no_alternative, at_risk, alternatives = 0, 0, 0, {}
    top = []
    for edge in graph.in_edges(content_id, "WATCHED"):
        if edge["props"]["share"] < FOLLOW_SHARE:
            continue
        account = graph.nodes[edge["source"]]
        shares = {e["target"]: e["props"]["share"] for e in graph.out_edges(account["id"], "WATCHED")}
        bridge = content_bridge(graph, shares, account["props"]["language"], as_of, exclude=(content_id,))
        accounts += 1
        if bridge:
            alternatives[bridge["title"]] = alternatives.get(bridge["title"], 0) + 1
        else:
            no_alternative += 1
        risk = account["props"].get("p_voluntary")
        if risk is not None:
            top.append({"user_id": account["id"].split(":", 1)[1], "share": edge["props"]["share"],
                        "p_voluntary": risk, "alternative": bridge["title"] if bridge else None})
            at_risk += account["props"].get("high_risk", 0)
    top.sort(key=lambda item: -item["p_voluntary"])
    return {"accounts": accounts, "no_alternative": no_alternative, "high_risk": at_risk,
            "alternatives": sorted(alternatives.items(), key=lambda kv: -kv[1]), "top_accounts": top[:25]}
