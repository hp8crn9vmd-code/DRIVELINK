"""Validate root build-plugin graph and preserve reproducible shortest exposure paths."""
from collections import deque
from verify_dependency_coverage import safe_segment

ROOT = "@root"
REQUIRED = {("com.android.tools.build", "gradle"), ("org.jetbrains.kotlin", "kotlin-gradle-plugin")}

def paths(graph, pins):
    if not isinstance(graph, dict) or set(graph) != {"components", "edges"}:
        raise ValueError("unexpected build graph")
    items, edges = graph["components"], graph["edges"]
    if not isinstance(items, list) or not isinstance(edges, list) or not items:
        raise ValueError("empty or invalid build graph")
    def key(value):
        if not isinstance(value, str) or len(value.split(":")) != 3:
            raise ValueError("invalid build coordinate")
        return tuple(safe_segment(x) for x in value.split(":"))
    keys = {v: key(v) for v in items}
    if len(keys) != len(items) or not set(keys.values()) <= pins:
        raise ValueError("duplicate or unpinned build component")
    if not REQUIRED <= {k[:2] for k in keys.values()}:
        raise ValueError("required root plugin implementation missing")
    children = {v: set() for v in [ROOT, *keys]}
    for edge in edges:
        if not isinstance(edge, list) or len(edge) != 2:
            raise ValueError("invalid build edge")
        a, b = edge
        if a not in children or b not in keys:
            raise ValueError("unknown build edge endpoint")
        if b in children[a]:
            raise ValueError("duplicate build edge")
        children[a].add(b)
    seen = {ROOT: [ROOT]}
    queue = deque([ROOT])
    while queue:
        a = queue.popleft()
        for b in sorted(children[a]):
            if b not in seen:
                seen[b] = seen[a] + [b]
                queue.append(b)
    if set(seen) != set(children):
        raise ValueError("unreachable build component")
    return {keys[v]: seen[v] for v in keys}
