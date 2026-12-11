from __future__ import annotations
import os
import re
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
from typing import Dict, List, Optional

from rst_state import RSTProject, capitalise_rel


def _xml_attr(val: str) -> str:
    return escape(str(val), {'"': "&quot;"})


def _xml_text(val: str) -> str:
    return escape(str(val), {"'": "&apos;", '"': "&quot;"})


# ---------------------------------------------------------------------------
# 1. Plain Text Import
# ---------------------------------------------------------------------------

def load_plain_text(proj: RSTProject, raw_text: str, file_path: str = "") -> None:
    """Splits plain text into initial sentence/line segments on proj."""
    proj.clear_structure()
    proj.rst_file = ""
    proj.text_file = file_path
    proj.changed = 0

    lines = [ln.strip() for ln in raw_text.splitlines() if ln.strip()]
    if not lines:
        lines = [""]

    for line in lines:
        proj.new_text_node(line)


# ---------------------------------------------------------------------------
# 2. Classic Relation Set Import / Export (e.g., Mick's .rel plain-text files)
# ---------------------------------------------------------------------------

def load_relations_master(proj: RSTProject, filepath: str) -> None:
    """
    Loads a classic RSTTool plain-text relation set file:
        Elaboration rst
        Contrast multinuc
    """
    rst_rels: List[str] = []
    multinuc_rels: List[str] = []

    with open(filepath, "r", encoding="utf-8", errors="replace") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.rsplit(maxsplit=1)
            if len(parts) != 2:
                continue
            raw_name, rtype = parts[0].strip(), parts[1].strip().lower()
            name = capitalise_rel(raw_name)
            if not name:
                continue
            if rtype == "rst" and name not in rst_rels:
                rst_rels.append(name)
            elif rtype == "multinuc" and name not in multinuc_rels:
                multinuc_rels.append(name)

    if "???" not in rst_rels:
        rst_rels.insert(0, "???")

    proj.relations = {"rst": rst_rels, "multinuc": multinuc_rels}
    proj.relations_file = filepath
    proj.relations_modified = 0


def save_relations_master(proj: RSTProject, filepath: str) -> None:
    """Saves proj.relations in Mick O'Donnell's classic plain-text format."""
    with open(filepath, "w", encoding="utf-8", newline="\r\n") as f:
        for name in proj.relations.get("rst", []):
            clean = name.strip().replace(" ", "-")
            if clean:
                f.write(f"{clean} rst\n")
        for name in proj.relations.get("multinuc", []):
            clean = name.strip().replace(" ", "-")
            if clean:
                f.write(f"{clean} multinuc\n")
    proj.relations_file = filepath
    proj.relations_modified = 0


# ---------------------------------------------------------------------------
# 3. .rs3 / .rst XML Import & Export
# ---------------------------------------------------------------------------

def load_rs3_file(proj: RSTProject, filepath: str) -> None:
    """
    Loads an RSTTool .rs3 / .rst XML file into RSTProject.
    Handles 'rst', 'multinuc', and 'schema' relations, unlinked segments,
    multiple top-level trees, and duplicate/empty header entries.
    """
    tree = ET.parse(filepath)
    root = tree.getroot()
    if root.tag.lower() != "rst":
        raise ValueError(f"Expected <rst> root element, got <{root.tag}>")

    proj.clear_structure()
    proj.init_relations(with_defaults=False)

    # 1. Parse <header><relations>
    header = root.find("header")
    if header is not None:
        rels_el = header.find("relations")
        if rels_el is not None:
            for rel_el in rels_el.findall("rel"):
                raw_name = (rel_el.get("name") or "").strip()
                if not raw_name:
                    continue
                name = capitalise_rel(raw_name)
                schema = (rel_el.get("schema") or "").strip()
                rtype = (rel_el.get("type") or "").strip().lower()

                if rtype == "multinuc":
                    if name not in proj.relations["multinuc"]:
                        proj.relations["multinuc"].append(name)
                elif schema or rtype == "schema":
                    # Treat schema relations as rst-compatible links unless already multinuc
                    if name not in proj.relations["rst"]:
                        proj.relations["rst"].append(name)
                else:
                    if name not in proj.relations["rst"]:
                        proj.relations["rst"].append(name)

    if "???" not in proj.relations["rst"]:
        proj.relations["rst"].insert(0, "???")

    # 2. Parse <body> (<segment> and <group>)
    body = root.find("body")
    pending_links: List[tuple[int, int, str]] = []

    if body is not None:
        for el in body:
            tag = el.tag.lower()
            id_str = (el.get("id") or "").strip()
            if not id_str.isdigit():
                continue
            nid = int(id_str)

            parent_str = (el.get("parent") or "").strip()
            parent_id = int(parent_str) if parent_str.isdigit() else None
            raw_rel = (el.get("relname") or "").strip()
            relname = capitalise_rel(raw_rel) if raw_rel else ""

            if tag == "segment":
                text = (el.text or "").strip("\r\n")
                proj.new_text_node(text=text, forced_id=nid)
            elif tag == "group":
                gtype = (el.get("type") or "span").strip().lower()
                if gtype == "schema":
                    gtype = "span"
                elif gtype not in ("span", "multinuc"):
                    gtype = "span"
                proj.new_group_node(gtype=gtype, forced_id=nid)

            if parent_id is not None:
                pending_links.append((nid, parent_id, relname))

    # 3. Wire parent/child pointers & auto-register any undeclared relations
    for cid, pid, relname in pending_links:
        if cid not in proj.nodes or pid not in proj.nodes:
            continue
        cnode = proj.nodes[cid]
        pnode = proj.nodes[pid]
        cnode.parent = pid
        cnode.relname = relname
        if cid not in pnode.children:
            pnode.children.append(cid)

        if relname and relname != "Span":
            if relname not in proj.relations["rst"] and relname not in proj.relations["multinuc"]:
                if pnode.ntype == "multinuc":
                    proj.relations["multinuc"].append(relname)
                else:
                    proj.relations["rst"].append(relname)

    # 4. Recompute subtree spans for all root nodes
    for nid, node in proj.nodes.items():
        if node.parent is None:
            proj.set_subtree_node_span(nid)

    proj.rst_file = filepath
    proj.relations_file = ""
    proj.changed = 0
    proj.relations_modified = 0


def save_rs3_file(proj: RSTProject, filepath: str) -> None:
    """Saves RSTProject to Mick O'Donnell's .rs3 / .rst XML format."""
    lines: List[str] = ["<rst>", "  <header>", "    <relations>"]

    for name in proj.relations.get("rst", []):
        if name.strip():
            lines.append(f'      <rel name="{_xml_attr(name.lower())}" type="rst" />')
    for name in proj.relations.get("multinuc", []):
        if name.strip():
            lines.append(f'      <rel name="{_xml_attr(name.lower())}" type="multinuc" />')

    lines.extend(["    </relations>", "  </header>", "  <body>"])

    for nid in proj.text_nodes:
        node = proj.nodes.get(nid)
        if not node:
            continue
        attrs = [f'id="{node.nid}"']
        if node.parent is not None:
            attrs.append(f'parent="{node.parent}"')
        if node.relname:
            rel_out = "span" if node.relname == "Span" else node.relname.lower()
            attrs.append(f'relname="{_xml_attr(rel_out)}"')
        lines.append(f'    <segment {" ".join(attrs)}>{_xml_text(node.text)}</segment>')

    for nid in sorted(proj.group_nodes):
        node = proj.nodes.get(nid)
        if not node:
            continue
        attrs = [f'id="{node.nid}"', f'type="{_xml_attr(node.ntype)}"']
        if node.parent is not None:
            attrs.append(f'parent="{node.parent}"')
        if node.relname:
            rel_out = "span" if node.relname == "Span" else node.relname.lower()
            attrs.append(f'relname="{_xml_attr(rel_out)}"')
        lines.append(f'<group {" ".join(attrs)} />')

    lines.extend(["  </body>", "</rst>"])

    with open(filepath, "w", encoding="utf-8", newline="\r\n") as f:
        f.write("\n".join(lines) + "\n")

    proj.rst_file = filepath
    proj.changed = 0
