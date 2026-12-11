from __future__ import annotations
import copy
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
import re

def normalize_text(text: str) -> str:
    """Collapse internal whitespace/newlines to a single space and strip ends."""
    return re.sub(r"\s+", " ", text).strip()

DEFAULT_RST_RELATIONS: List[str] = [
    "Antithesis", "Attribution", "Background", "Cause", "Circumstance",
    "Concession", "Condition", "Elaboration", "Enablement", "Evaluation",
    "Evaluation-n", "Evidence", "Explanation", "Interpretation", "Justify",
    "Manner", "Means", "Motivation", "Otherwise", "Preparation", "Purpose",
    "Question", "Reason", "Restatement", "Result", "Solutionhood", "Summary",
]

DEFAULT_MULTINUC_RELATIONS: List[str] = [
    "Conjunction", "Contrast", "Disjunction", "Joint", "List",
    "Multinuclear", "Same-Unit", "Sequence",
]


def capitalise_rel(name: str) -> str:
    s = name.strip()
    if not s:
        return ""
    if s.lower() == "span":
        return "Span"
    return s[0].upper() + s[1:]


@dataclass
class NodeRecord:
    nid: int
    ntype: str = "text"  # "text", "span", or "multinuc"
    text: str = ""
    visible: int = 1
    xpos: float = 0.0
    ypos: float = 0.0
    span: Optional[Tuple[int, int]] = None
    collapsed_under: int = 0
    relname: str = ""
    parent: Optional[int] = None
    children: List[int] = field(default_factory=list)
    # Canvas widget item IDs
    textwgt: Optional[int] = None
    spanwgt: Optional[int] = None
    arrowwgt: Optional[int] = None
    labelwgt: Optional[int] = None
    boxwgt: Optional[int] = None
    collwgt: Optional[int] = None


class RSTProject:

    def __init__(self) -> None:
        self.node_width: int = 100
        self.y_top: int = 30
        self.y_incr: int = 30
#        self.orientation: str = "horizontal"
        self.font_family: str = "Arial"
        self.font_size: int = 10

        self.colors: Dict[str, str] = {
            "text": "black",
            "relation": "#922B21",
            "span": "#1E8449",
            "background": "#FCD98E",
            "buttons": "#F6C19E",
        }

        self.rst_file: str = ""
        self.text_file: str = ""
        self.relations_file: str = ""
        self.changed: int = 0
        self.relations_modified: int = 0

        self.nodes: Dict[int, NodeRecord] = {}
        self.text_nodes: List[int] = []
        self.group_nodes: List[int] = []
        self.last_tag: int = 0
        self.unused_tags: List[int] = []

        self.relations: Dict[str, List[str]] = {
            "rst": list(DEFAULT_RST_RELATIONS),
            "multinuc": list(DEFAULT_MULTINUC_RELATIONS),
        }

    @property
    def half_node_width(self) -> float:
        return self.node_width / 2.0

    def reset_all(self) -> None:
        self.changed = 0
        self.relations_modified = 0
        self.clear_structure()
        self.init_relations(with_defaults=True)
        self.rst_file = ""
        self.text_file = ""
        self.relations_file = ""

    def clear_structure(self) -> None:
        self.nodes.clear()
        self.text_nodes.clear()
        self.group_nodes.clear()
        self.last_tag = 0
        self.unused_tags.clear()

    def init_relations(self, with_defaults: bool = False) -> None:
        if with_defaults:
            self.relations = {
                "rst": list(DEFAULT_RST_RELATIONS),
                "multinuc": list(DEFAULT_MULTINUC_RELATIONS),
            }
        else:
            self.relations = {"rst": [], "multinuc": []}

    def new_node(self, forced_id: Optional[int] = None) -> int:
        if forced_id is not None:
            nid = forced_id
            self.last_tag = max(self.last_tag, nid)
            if nid in self.unused_tags:
                self.unused_tags.remove(nid)
        elif not self.unused_tags:
            self.last_tag += 1
            nid = self.last_tag
        else:
            nid = self.unused_tags.pop(0)
        self.nodes[nid] = NodeRecord(nid=nid)
        return nid



    def new_text_node(self, text: str = "", forced_id: Optional[int] = None) -> int:
        nid = self.new_node(forced_id)
        node = self.nodes[nid]
        node.ntype = "text"
        node.text = re.sub(r"\s+", " ", text).strip()
        node.span = (nid, nid)
        self.text_nodes.append(nid)
        return nid

    def insert_text_node_after(self, after_nid: Optional[int], text: str = "") -> int:
        """Create an unlinked orphan text node and insert it after after_nid (or at start if None)."""
        nid = self.new_node()
        node = self.nodes[nid]
        node.ntype = "text"
        node.text = re.sub(r"\s+", " ", text).strip()
        node.span = (nid, nid)
        if after_nid is not None and after_nid in self.text_nodes:
            idx = self.text_nodes.index(after_nid) + 1
            self.text_nodes.insert(idx, nid)
        else:
            self.text_nodes.insert(0, nid)
        return nid




    def detach_and_delete_text_node(self, nid: int) -> None:
        """Unlink a text node from the tree, clean up empty/singleton group parents, and delete it."""
        node = self.nodes.get(nid)
        if not node:
            return

        # 1. Orphan any satellites attached directly to this node
        for cid in list(node.children):
            cnode = self.nodes.get(cid)
            if cnode:
                cnode.parent = None
                cnode.relname = ""
        node.children.clear()

        # 2. Detach from parent and collapse singleton group nodes if needed
        parent_id = node.parent
        node.parent = None
        node.relname = ""
        if parent_id is not None and parent_id in self.nodes:
            pnode = self.nodes[parent_id]
            if nid in pnode.children:
                pnode.children.remove(nid)
            self._cleanup_singleton_group(parent_id)

        # 3. Remove from text_nodes and recycle ID
        if nid in self.text_nodes:
            self.text_nodes.remove(nid)
        del self.nodes[nid]
        if nid not in self.unused_tags:
            self.unused_tags.append(nid)

    def _cleanup_singleton_group(self, gid: int) -> None:
        """If a span/multinuc group has <= 1 child left, promote its remaining child and delete the group."""
        gnode = self.nodes.get(gid)
        if not gnode or gnode.ntype not in ("span", "multinuc"):
            return

        if len(gnode.children) == 1:
            sole_child = gnode.children[0]
            cnode = self.nodes.get(sole_child)
            gp_id = gnode.parent
            if cnode:
                cnode.parent = gp_id
                cnode.relname = gnode.relname if gp_id is not None else ""
                if gp_id is not None and gp_id in self.nodes:
                    gp_node = self.nodes[gp_id]
                    idx = gp_node.children.index(gid) if gid in gp_node.children else len(gp_node.children)
                    if gid in gp_node.children:
                        gp_node.children.remove(gid)
                    gp_node.children.insert(idx, sole_child)
            if gid in self.group_nodes:
                self.group_nodes.remove(gid)
            del self.nodes[gid]
            if gid not in self.unused_tags:
                self.unused_tags.append(gid)
            if gp_id is not None:
                self.recalculate_span(gp_id)
        elif len(gnode.children) == 0:
            gp_id = gnode.parent
            if gp_id is not None and gp_id in self.nodes and gid in self.nodes[gp_id].children:
                self.nodes[gp_id].children.remove(gid)
            if gid in self.group_nodes:
                self.group_nodes.remove(gid)
            del self.nodes[gid]
            if gid not in self.unused_tags:
                self.unused_tags.append(gid)
            if gp_id is not None:
                self._cleanup_singleton_group(gp_id)
        else:
            self.recalculate_span(gid)


    def new_group_node(self, gtype: str, forced_id: Optional[int] = None) -> int:
        nid = self.new_node(forced_id)
        node = self.nodes[nid]
        node.ntype = gtype
        self.group_nodes.append(nid)
        return nid

    def group_node_p(self, nid: int) -> bool:
        return nid in self.nodes and self.nodes[nid].ntype in ("span", "multinuc")

    def text_node_p(self, nid: int) -> bool:
        return nid in self.nodes and self.nodes[nid].ntype == "text"

    def relation_type(self, rel: str) -> str:
        if not rel:
            return ""
        if rel == "Span":
            return "span"
        if rel in self.relations["rst"]:
            return "rst"
        if rel in self.relations["multinuc"]:
            return "multinuc"
        return ""

    def group_relation_p(self, rel: str) -> bool:
        return rel == "Span" or (rel in self.relations["multinuc"])

    def rst_relation_p(self, rel: str) -> bool:
        return bool(rel) and (rel in self.relations["rst"])

    def multinuc_relation_p(self, rel: str) -> bool:
        return bool(rel) and (rel in self.relations["multinuc"])

    def find_top_nuc(self, nid: int) -> int:
        visited = set()
        curr = nid
        while curr in self.nodes and self.nodes[curr].parent is not None:
            if curr in visited:
                break
            visited.add(curr)
            curr = self.nodes[curr].parent
        return curr

    def find_node_nucleus(self, nid: int) -> Optional[int]:
        if self.text_node_p(nid):
            return nid
        node = self.nodes.get(nid)
        if not node or not node.children:
            return nid
        for cid in node.children:
            if cid in self.nodes and self.relation_type(self.nodes[cid].relname) == node.ntype:
                return cid
        return None

    def find_bottom_nuc(self, nid: int, _visited: Optional[set] = None) -> int:
        if _visited is None:
            _visited = set()
        if nid in _visited or self.text_node_p(nid):
            return nid
        _visited.add(nid)
        nuc = self.find_node_nucleus(nid)
        if nuc is None or nuc == nid:
            return nid
        return self.find_bottom_nuc(nuc, _visited)

    def circular_link_p(self, cand_parent: int, cand_child: int) -> bool:
        visited = set()
        curr: Optional[int] = cand_parent
        while curr is not None and curr in self.nodes:
            if curr == cand_child or curr in visited:
                return True
            visited.add(curr)
            curr = self.nodes[curr].parent
        return False

    def nid_position(self, nid: Optional[int]) -> int:
        if nid is None or nid not in self.text_nodes:
            return 99999
        return self.text_nodes.index(nid) + 1

    def leftmost(self, n1: Optional[int], n2: Optional[int]) -> Optional[int]:
        if n2 is None:
            return n1
        if n1 is None:
            return n2
        return n1 if self.nid_position(n1) < self.nid_position(n2) else n2

    def rightmost(self, n1: Optional[int], n2: Optional[int]) -> Optional[int]:
        if n2 is None:
            return n1
        if n1 is None:
            return n2
        return n1 if self.nid_position(n1) > self.nid_position(n2) else n2

    def find_node_span(self, nid: int, _visited: Optional[set] = None) -> Optional[Tuple[int, int]]:
        if _visited is None:
            _visited = set()
        if nid in _visited or nid not in self.nodes:
            return None
        _visited.add(nid)

        node = self.nodes[nid]
        if node.ntype == "text":
            return (nid, nid)
        if not node.children:
            return None

        lo: Optional[int] = None
        hi: Optional[int] = None
        if node.ntype == "span":
            for child in node.children:
                if child in self.nodes and self.nodes[child].relname == "Span":
                    cspan = self.nodes[child].span or self.find_node_span(child, _visited)
                    if cspan:
                        lo, hi = cspan[0], cspan[1]
                    for sat in self.nodes[child].children:
                        if sat in self.nodes and self.rst_relation_p(self.nodes[sat].relname):
                            sspan = self.nodes[sat].span or self.find_node_span(sat, _visited)
                            if sspan:
                                lo = self.leftmost(sspan[0], lo)
                                hi = self.rightmost(sspan[1], hi)
            if lo is None and node.children:
                return self.find_node_span(node.children[0], _visited)
        else:
            for child in node.children:
                if child in self.nodes and self.group_relation_p(self.nodes[child].relname):
                    cspan = self.nodes[child].span or self.find_node_span(child, _visited)
                    if cspan:
                        lo = self.leftmost(cspan[0], lo)
                        hi = self.rightmost(cspan[1], hi)
        return (lo, hi) if (lo is not None and hi is not None) else None

    def recalculate_span(self, nid: Optional[int]) -> None:
        visited = set()
        curr = nid
        while curr is not None and curr in self.nodes and curr not in visited:
            visited.add(curr)
            self.nodes[curr].span = self.find_node_span(curr)
            curr = self.nodes[curr].parent

    def set_subtree_node_span(self, nid: int, _visited: Optional[set] = None) -> None:
        if _visited is None:
            _visited = set()
        if nid in _visited or nid not in self.nodes:
            return
        _visited.add(nid)
        for cid in self.nodes[nid].children:
            self.set_subtree_node_span(cid, _visited)
        self.nodes[nid].span = self.find_node_span(nid)

    def make_span_label(self, span: Optional[Tuple[int, int]]) -> str:
        if not span:
            return ""
        p1, p2 = self.nid_position(span[0]), self.nid_position(span[1])
        return f"{p1}" if p1 == p2 else f"{p1}-{p2}"

    def leftmost_visible(self, nid: int, _visited: Optional[set] = None) -> Optional[int]:
        if _visited is None:
            _visited = set()
        if nid in _visited or nid not in self.nodes or self.nodes[nid].visible == 0:
            return None
        _visited.add(nid)
        if self.text_node_p(nid):
            return nid
        best_child: Optional[int] = None
        best_pos = 99999
        for cid in self.nodes[nid].children:
            cnode = self.nodes.get(cid)
            if cnode and cnode.visible == 1 and self.group_relation_p(cnode.relname) and cnode.span:
                pos = self.nid_position(cnode.span[1])
                if pos < best_pos:
                    best_child, best_pos = cid, pos
        if best_child is None:
            return nid
        return self._extended_leftmost_visible(best_child, best_pos, _visited)

    def _extended_leftmost_visible(self, nid: int, nid_pos: int, _visited: set) -> Optional[int]:
        best = nid
        best_pos = nid_pos
        for cid in self.nodes[nid].children:
            cnode = self.nodes.get(cid)
            if cnode and cnode.visible == 1 and self.rst_relation_p(cnode.relname) and cnode.span:
                pos = self.nid_position(cnode.span[1])
                if pos < best_pos:
                    best, best_pos = cid, pos
        if best == nid:
            return self.leftmost_visible(nid, _visited)
        return self._extended_leftmost_visible(best, best_pos, _visited)

    def rightmost_visible(self, nid: int, _visited: Optional[set] = None) -> Optional[int]:
        if _visited is None:
            _visited = set()
        if nid in _visited or nid not in self.nodes or self.nodes[nid].visible == 0:
            return None
        _visited.add(nid)
        if self.text_node_p(nid):
            return nid
        best_child: Optional[int] = None
        best_pos = 0
        for cid in self.nodes[nid].children:
            cnode = self.nodes.get(cid)
            if cnode and cnode.visible == 1 and self.group_relation_p(cnode.relname) and cnode.span:
                pos = self.nid_position(cnode.span[0])
                if pos > best_pos:
                    best_child, best_pos = cid, pos
        if best_child is None:
            return nid
        return self._extended_rightmost_visible(best_child, best_pos, _visited)

    def _extended_rightmost_visible(self, nid: int, nid_pos: int, _visited: set) -> Optional[int]:
        best = nid
        best_pos = nid_pos
        for cid in self.nodes[nid].children:
            cnode = self.nodes.get(cid)
            if cnode and cnode.visible == 1 and self.rst_relation_p(cnode.relname) and cnode.span:
                pos = self.nid_position(cnode.span[0])
                if pos > best_pos:
                    best, best_pos = cid, pos
        if best == nid:
            return self.rightmost_visible(nid, _visited)
        return self._extended_rightmost_visible(best, best_pos, _visited)

    def to_snapshot(self) -> Dict[str, Any]:
        return {
            "nodes": copy.deepcopy(self.nodes),
            "text_nodes": list(self.text_nodes),
            "group_nodes": list(self.group_nodes),
            "last_tag": self.last_tag,
            "unused_tags": list(self.unused_tags),
            "relations": copy.deepcopy(self.relations),
        }

    def restore_snapshot(self, snap: Dict[str, Any]) -> None:
        self.nodes = copy.deepcopy(snap["nodes"])
        self.text_nodes = list(snap["text_nodes"])
        self.group_nodes = list(snap["group_nodes"])
        self.last_tag = snap["last_tag"]
        self.unused_tags = list(snap["unused_tags"])
        self.relations = copy.deepcopy(snap["relations"])


