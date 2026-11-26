"""Hierarchy semantics ported from the Slovko linguist demo's build.hierarchy."""
from collections import defaultdict, deque
from graphlib import TopologicalSorter

PARENT_TYPES = {"hypernym", "instance_hypernym"}
CHILD_TYPES = {"hyponym", "instance_hyponym"}
HIERARCHY = PARENT_TYPES | CHILD_TYPES


def navigation(ids, relations, audit):
    parents = {key: set() for key in ids}
    children = defaultdict(set)
    for edge in relations:
        if edge["type"] not in HIERARCHY:
            continue
        child, parent = edge["source_id"], edge["target_id"]
        if edge["type"] in CHILD_TYPES:
            child, parent = parent, child
        parents[child].add(parent)
        children[parent].add(child)
    # Reject cycles anywhere, including components unreachable from the primary root.
    TopologicalSorter(parents).prepare()
    root = audit["root"]
    paths = {root: [root]}
    queue = deque([root])
    while queue:
        parent = queue.popleft()
        for child in sorted(children[parent]):
            if child not in paths:
                paths[child] = [*paths[parent], child]
                queue.append(child)
    if set(paths) != set(audit["connected_ids"]):
        raise ValueError("Root paths differ from the final audited set")
    if sum(map(len, parents.values())) != audit["normalized_edges"]:
        raise ValueError("Hierarchy edge count differs from the final audit")
    return parents, children, paths
