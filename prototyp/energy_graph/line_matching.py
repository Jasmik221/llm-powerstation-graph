"""Diagnostic only. Reference IDs are fixed independently of model-generated names."""
from collections import Counter, defaultdict
from copy import deepcopy
from .pilot import ALIASES

UNNAMED = {
    "dev-pse-lomza-v2": {"line_narew", "line_ostroleka"},
    "dev-pse-polaniec-v2": {"line"},
}


def key(node):
    name = " ".join(node["name"].casefold().split())
    if node["type"] == "Station":
        name = ALIASES.get(name, name)
    return node["type"], name


def by_endpoints(graph):
    nodes = {n["id"]: n for n in graph["entities"]}
    counts = Counter(map(key, nodes.values()))
    pairs = defaultdict(list)
    blocked = set()
    for edge in graph["relationships"]:
        if edge["type"] != "CONNECTS":
            continue
        a, b = edge["source"], edge["target"]
        if b not in nodes or nodes[b]["type"] == "Line":
            blocked.update([a, b])
        else:
            pairs[a].append(key(nodes[b]))
    unique = defaultdict(list)
    for uid, ends in pairs.items():
        if uid not in nodes or uid in blocked or nodes[uid]["type"] != "Line":
            continue
        if len(ends) == len(set(ends)) == 2 and all(counts[e] == 1 for e in ends):
            unique[tuple(sorted(ends))].append(nodes[uid])
    return {pair: items[0] for pair, items in unique.items() if len(items) == 1}


def diagnostic_copy(case, draft):
    graph = deepcopy(draft)
    ref = by_endpoints(case["gold"])
    found = by_endpoints(graph)
    occupied = Counter(map(key, graph["entities"]))
    changes = []
    for pair, node in found.items():
        target = ref.get(pair)
        if not target or target["id"] not in UNNAMED.get(case["id"], set()):
            continue
        if occupied[key(target)] or occupied[key(node)] != 1:
            continue
        changes.append({"from": node["name"], "to": target["name"], "ends": pair})
        node["name"] = target["name"]
    return graph, changes

