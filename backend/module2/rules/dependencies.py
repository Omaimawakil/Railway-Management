"""
Rule engine, chunk C2a: dependencies and ordering (which task must come first inside a block?).

Where the order comes from
    1. RULE edges (hard). The `dependency_rule` text of a compatibility rule that covers the pair:
         "Ballast before final geometry check"   -> the Ballast task goes first
         "Engineering first; S&T testing second" -> the Engineering task goes first
       Rules whose text says nothing about order ("Parallel if work zones do not conflict",
       "Same power block preferred") create no edge.
    2. DEFAULT edges (soft). Engineering work is listed before S&T work in a bundle. This only
       decides the printed sequence. It is dropped whenever it would contradict a RULE edge, and
       it is NOT a finish-to-start constraint when the data says the departments work in parallel.

A hard edge can be violated; a soft edge only produces a warning.
Pure Python. Same task documents as compatibility.py.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Set, Tuple

from module2.rules.compatibility import find_rule

# codes
ORDER_OK = "ORDER_OK"
DEPENDENCY_CYCLE = "DEPENDENCY_CYCLE"

# edge kinds
KIND_RULE = "RULE"
KIND_DEFAULT = "DEFAULT"

DEFAULT_FIRST_DEPT = "Engineering"
DEFAULT_SECOND_DEPT = "S&T"
APPLY_DEFAULT_ENGINEERING_FIRST = True


@dataclass(frozen=True)
class Edge:
    first: str            # task_id that must come first
    second: str           # task_id that must come after
    kind: str             # KIND_RULE or KIND_DEFAULT
    rule_id: Optional[str]
    reason: str


@dataclass
class OrderResult:
    ok: bool
    code: str
    reason: str
    sequence: List[dict] = field(default_factory=list)
    edges: List[Edge] = field(default_factory=list)
    dropped_soft: List[Edge] = field(default_factory=list)


@dataclass
class SequenceCheck:
    ok: bool
    violations: List[Edge] = field(default_factory=list)   # hard edges that are broken
    warnings: List[Edge] = field(default_factory=list)     # soft edges that are not followed


# ----------------------------------------------------------------- reading the rule text
def _tokens(text: str) -> Set[str]:
    return set(re.findall(r"[a-z0-9&]+", text.lower()))


def _clause_first(dependency_rule: str) -> Optional[str]:
    """The part of the rule text that names what goes first, or None if the text has no order."""
    text = (dependency_rule or "").lower()
    if " before " in text:
        return text.split(" before ")[0]
    m = re.search(r"(.*?)\bfirst\b", text)
    if m and m.group(1).strip():
        return m.group(1)
    return None


def first_side(rule: dict) -> Optional[str]:
    """Return 'a' or 'b': which side of the rule (department_a/category_a or _b) goes first.
    None if the text gives no order or the order cannot be read safely."""
    clause = _clause_first(rule.get("dependency_rule"))
    if clause is None:
        return None
    words = _tokens(clause)

    def by_category(side):
        cat = (rule.get(f"task_category_{side}") or "").lower().split()
        return bool(cat) and cat[0] in words

    def by_department(side):
        return (rule.get(f"department_{side}") or "").lower() in words

    for test in (by_category, by_department):
        a, b = test("a"), test("b")
        if a != b:
            return "a" if a else "b"
    return None


def _task_is_rule_side_a(a: dict, b: dict, rule: dict) -> bool:
    """True if task `a` plays the 'a' side of the rule (same test order as find_rule)."""
    from module2.rules.compatibility import _categories
    ca, cb = _categories(a), _categories(b)
    return bool(rule["department_a"] == a["department"] and rule["department_b"] == b["department"]
                and rule["task_category_a"] in ca and rule["task_category_b"] in cb)


# ----------------------------------------------------------------- edges
def pair_edge(a: dict, b: dict, rules: Sequence[dict]) -> Optional[Edge]:
    """The ordering edge between two tasks, or None. Order of a and b does not matter."""
    found = find_rule(a, b, rules)
    if found:
        rule = found[0]
        side = first_side(rule)
        if side is not None:
            a_is_side_a = _task_is_rule_side_a(a, b, rule)
            first, second = (a, b) if a_is_side_a == (side == "a") else (b, a)
            return Edge(first["task_id"], second["task_id"], KIND_RULE, rule["rule_id"],
                        f"{rule['rule_id']}: {rule['dependency_rule']}")
    if APPLY_DEFAULT_ENGINEERING_FIRST:
        depts = {a["department"], b["department"]}
        if depts == {DEFAULT_FIRST_DEPT, DEFAULT_SECOND_DEPT}:
            first, second = (a, b) if a["department"] == DEFAULT_FIRST_DEPT else (b, a)
            return Edge(first["task_id"], second["task_id"], KIND_DEFAULT, None,
                        "default: Engineering work is listed before S&T work")
    return None


def dependency_edges(bundle: Sequence[dict], rules: Sequence[dict]) -> List[Edge]:
    """Every ordering edge among the tasks of a bundle."""
    edges = []
    for i in range(len(bundle)):
        for j in range(i + 1, len(bundle)):
            e = pair_edge(bundle[i], bundle[j], rules)
            if e:
                edges.append(e)
    return edges


# ----------------------------------------------------------------- ordering
def _reaches(start: str, goal: str, graph: Dict[str, Set[str]]) -> bool:
    seen, stack = set(), [start]
    while stack:
        n = stack.pop()
        if n == goal:
            return True
        if n in seen:
            continue
        seen.add(n)
        stack.extend(graph.get(n, ()))
    return False


def _topological(ids: List[str], graph: Dict[str, Set[str]]) -> Optional[List[str]]:
    """Stable topological order (ties keep the original position). None if there is a cycle."""
    indeg = {i: 0 for i in ids}
    for u in ids:
        for v in graph.get(u, ()):
            indeg[v] += 1
    out, remaining = [], list(ids)
    while remaining:
        nxt = next((i for i in remaining if indeg[i] == 0), None)
        if nxt is None:
            return None
        remaining.remove(nxt)
        out.append(nxt)
        for v in graph.get(nxt, ()):
            indeg[v] -= 1
    return out


def order_bundle(bundle: Sequence[dict], rules: Sequence[dict]) -> OrderResult:
    """Put the tasks of a bundle in a valid working sequence.
    Fails only if the rules contradict each other (a cycle of hard edges)."""
    ids = [t["task_id"] for t in bundle]
    by_id = {t["task_id"]: t for t in bundle}
    edges = dependency_edges(bundle, rules)
    hard = [e for e in edges if e.kind == KIND_RULE]
    soft = [e for e in edges if e.kind == KIND_DEFAULT]

    graph: Dict[str, Set[str]] = {i: set() for i in ids}
    for e in hard:
        graph[e.first].add(e.second)
    if _topological(ids, graph) is None:
        return OrderResult(False, DEPENDENCY_CYCLE,
                           "dependency rules contradict each other: " + "; ".join(e.reason for e in hard),
                           edges=edges)

    kept, dropped = list(hard), []
    for e in soft:
        if _reaches(e.second, e.first, graph):      # would contradict a hard edge
            dropped.append(e)
        else:
            graph[e.first].add(e.second)
            kept.append(e)

    seq_ids = _topological(ids, graph)
    return OrderResult(True, ORDER_OK, "sequence respects all dependency rules",
                       sequence=[by_id[i] for i in seq_ids], edges=kept, dropped_soft=dropped)


def check_sequence(sequence: Sequence[dict], rules: Sequence[dict]) -> SequenceCheck:
    """Does an already-ordered list of tasks respect the dependency rules?
    Hard (RULE) edges broken -> violations. Soft (DEFAULT) edges broken -> warnings only."""
    pos = {t["task_id"]: i for i, t in enumerate(sequence)}
    violations, warnings = [], []
    for e in dependency_edges(sequence, rules):
        if pos[e.first] > pos[e.second]:
            (violations if e.kind == KIND_RULE else warnings).append(e)
    return SequenceCheck(ok=not violations, violations=violations, warnings=warnings)
