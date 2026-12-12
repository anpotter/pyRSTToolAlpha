from __future__ import annotations
import difflib  # Add at top of rst_tabs.py
import re
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import Callable, Optional
from rst_io import load_relations_master, save_relations_master
from rst_state import RSTProject, capitalise_rel


class SegmentTab(tk.Frame):
    """Port of Segment.tcl (Text segmentation & editing tab)."""

    def __init__(self, parent: tk.Widget, proj: RSTProject, on_segments_updated: Callable[[], None]) -> None:
        super().__init__(parent, bg=proj.colors["background"])
        self.proj = proj
        self.on_segments_updated = on_segments_updated
        self.mode = "segment"

        tbar = tk.Frame(self, bg=proj.colors["background"], padx=6, pady=8)
        tbar.pack(side=tk.LEFT, anchor="nw")

        tk.Label(tbar, text="Modes:", fg="red", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack(anchor="w")
        self.seg_btn = tk.Button(tbar, text="Segment", width=13, bg=proj.colors["buttons"], command=lambda: self.set_mode("segment"))
        self.edit_btn = tk.Button(tbar, text="Edit", width=13, bg=proj.colors["buttons"], command=lambda: self.set_mode("edit"))
        self.seg_btn.pack(pady=1)
        self.edit_btn.pack(pady=1)

        tk.Label(tbar, text="Segment:", fg="red", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack(anchor="w", pady=(10, 0))
        tk.Button(tbar, text="Sentences", width=13, bg=proj.colors["buttons"], command=self._segment_sentences).pack(pady=1)
        tk.Button(tbar, text="Paragraphs", width=13, bg=proj.colors["buttons"], command=self._segment_paragraphs).pack(pady=1)
        tk.Button(tbar, text="Segment At", width=13, bg=proj.colors["buttons"], command=self._segment_at_mark).pack(pady=1)

        ed_frame = tk.Frame(self, bg=proj.colors["background"], padx=6, pady=6)
        ed_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.text_wgt = tk.Text(ed_frame, wrap=tk.WORD, bg="white", font=("Courier", 13), undo=True)
        sb = tk.Scrollbar(ed_frame, orient=tk.VERTICAL, command=self.text_wgt.yview)
        self.text_wgt.configure(yscrollcommand=sb.set)
        sb.pack(side=tk.RIGHT, fill=tk.Y)
        self.text_wgt.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.text_wgt.bind("<Button-1>", self._on_click)
        self.set_mode("segment")

    def set_mode(self, mode: str) -> None:
        self.mode = mode
        self.seg_btn.configure(relief=tk.SUNKEN if mode == "segment" else tk.RAISED)
        self.edit_btn.configure(relief=tk.SUNKEN if mode == "edit" else tk.RAISED)
        self.text_wgt.configure(cursor="bottom_tee" if mode == "segment" else "xterm")

##    def load_from_project(self) -> None:
##        self.text_wgt.delete("1.0", tk.END)
##        parts = [self.proj.nodes[nid].text for nid in self.proj.text_nodes if nid in self.proj.nodes]
##        self.text_wgt.insert("1.0", " //\n".join(parts))

    def load_from_project(self) -> None:
        self.text_wgt.delete("1.0", tk.END)
        parts = [
            self.proj.nodes[nid].text
            for nid in self.proj.text_nodes
            if nid in self.proj.nodes and self.proj.nodes[nid].text.strip()
        ]
        self.text_wgt.insert("1.0", " //\n".join(parts))

    def sync_to_project(self) -> None:
        raw = self.text_wgt.get("1.0", tk.END).strip()
        if not raw:
            return
        new_segs = [re.sub(r"\s+", " ", s.strip()) for s in raw.split("//") if s.strip()]
        old_nids = [nid for nid in self.proj.text_nodes if nid in self.proj.nodes]
        old_segs = [self.proj.nodes[nid].text for nid in old_nids]

        if new_segs == old_segs:
            return

        # Snapshot for Undo before modifying tree structure (if undo manager is attached)
        if hasattr(self.proj, "push_undo"):
            self.proj.push_undo()

        matcher = difflib.SequenceMatcher(None, old_segs, new_segs, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            elif tag == "replace":
                old_chunk = old_nids[i1:i2]
                new_chunk = new_segs[j1:j2]
                # Keep first segment's ID & relations (handles 1 -> N split or N -> 1 merge)
                keep_nid = old_chunk[0]
                self.proj.nodes[keep_nid].text = new_chunk[0]

                # Delete any extra merged/replaced old segments (right-to-left)
                for extra_nid in reversed(old_chunk[1:]):
                    self.proj.detach_and_delete_text_node(extra_nid)

                # Insert any newly split segments to the right as unlinked orphans
                prev_nid = keep_nid
                for extra_txt in new_chunk[1:]:
                    prev_nid = self.proj.insert_text_node_after(prev_nid, extra_txt)

            elif tag == "delete":
                for del_nid in reversed(old_nids[i1:i2]):
                    self.proj.detach_and_delete_text_node(del_nid)

            elif tag == "insert":
                prev_nid = old_nids[i1 - 1] if i1 > 0 else None
                for ins_txt in new_segs[j1:j2]:
                    prev_nid = self.proj.insert_text_node_after(prev_nid, ins_txt)

        # Refresh all subtree spans after segment shifts
        for nid in list(self.proj.nodes.keys()):
            if self.proj.nodes[nid].parent is None:
                self.proj.set_subtree_node_span(nid)

        self.proj.changed = 1
        self.on_segments_updated()

    def _on_click(self, event: tk.Event) -> Optional[str]:
        if self.mode != "segment":
            return None
        idx = self.text_wgt.index(f"@{event.x},{event.y}")
        line_txt = self.text_wgt.get(f"{idx} linestart", f"{idx} lineend")
        col = int(idx.split(".")[1])
        # If clicked near an existing '//' marker, remove it; otherwise insert ' // '
        for m in re.finditer(r"\s*//\s*", line_txt):
            if m.start() - 1 <= col <= m.end() + 1:
                line_no = idx.split(".")[0]
                self.text_wgt.delete(f"{line_no}.{m.start()}", f"{line_no}.{m.end()}")
                self.text_wgt.insert(f"{line_no}.{m.start()}", " ")
                return "break"
        self.text_wgt.insert(idx, " //\n")
        return "break"

    def _segment_sentences(self) -> None:
        raw = self.text_wgt.get("1.0", tk.END).replace("//", " ")
        raw = re.sub(r"\s+", " ", raw).strip()
        segs = [s.strip() for s in re.split(r"(?<=[.!?])\s+", raw) if s.strip()]
        self.text_wgt.delete("1.0", tk.END)
        self.text_wgt.insert("1.0", " //\n".join(segs))

    def _segment_paragraphs(self) -> None:
        raw = self.text_wgt.get("1.0", tk.END).replace("//", " ")
        paras = [re.sub(r"\s+", " ", p.strip()) for p in re.split(r"\n\s*\n+", raw) if p.strip()]
        self.text_wgt.delete("1.0", tk.END)
        self.text_wgt.insert("1.0", " //\n".join(paras))

    def _segment_at_mark(self) -> None:
        mark = simpledialog.askstring("Segment At", "Specify character(s) indicating segment boundary:", parent=self)
        if not mark:
            return
        raw = self.text_wgt.get("1.0", tk.END)
        segs = [s.strip() for s in raw.split(mark) if s.strip()]
        self.text_wgt.delete("1.0", tk.END)
        self.text_wgt.insert("1.0", " //\n".join(segs))
        
class RelationsTab(tk.Frame):
    """Port of Editrels.tcl (Relations editor tab, omitting Schemas)."""

    def __init__(self, parent: tk.Widget, proj: RSTProject, on_relations_changed: Callable[[], None]) -> None:
        super().__init__(parent, bg=proj.colors["background"])
        self.proj = proj
        self.on_relations_changed = on_relations_changed
        self.reltype = "rst"

        tbar = tk.Frame(self, bg=proj.colors["background"], padx=6, pady=8)
        tbar.pack(side=tk.LEFT, anchor="nw")

        tk.Label(tbar, text="File", fg="red", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack(anchor="w")
        tk.Button(tbar, text="Load", width=15, bg=proj.colors["buttons"], command=self._load_rels).pack(pady=1)
        tk.Button(tbar, text="Save", width=15, bg=proj.colors["buttons"], command=self._save_rels).pack(pady=1)
        tk.Button(tbar, text="Save as", width=15, bg=proj.colors["buttons"], command=self._save_rels_as).pack(pady=1)

        tk.Label(tbar, text="Type", fg="red", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack(anchor="w", pady=(10, 0))
        self.mono_btn = tk.Button(tbar, text="Mononuclear", width=15, bg=proj.colors["buttons"], command=lambda: self.set_reltype("rst"))
        self.multi_btn = tk.Button(tbar, text="Multinuclear", width=15, bg=proj.colors["buttons"], command=lambda: self.set_reltype("multinuc"))
        self.mono_btn.pack(pady=1)
        self.multi_btn.pack(pady=1)

        tk.Label(tbar, text="Actions", fg="red", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack(anchor="w", pady=(10, 0))
        tk.Button(tbar, text="Add Relation", width=15, bg=proj.colors["buttons"], command=self._add_rel).pack(pady=1)
        tk.Button(tbar, text="Delete Relation", width=15, bg=proj.colors["buttons"], command=self._delete_rel).pack(pady=1)
        tk.Button(tbar, text="Rename Relation", width=15, bg=proj.colors["buttons"], command=self._rename_rel).pack(pady=1)
        tk.Button(tbar, text="Move Up", width=15, bg=proj.colors["buttons"], command=lambda: self._move_rel(-1)).pack(pady=(6, 1))
        tk.Button(tbar, text="Move Down", width=15, bg=proj.colors["buttons"], command=lambda: self._move_rel(1)).pack(pady=1)

        main = tk.Frame(self, bg=proj.colors["background"], padx=20, pady=10)
        main.pack(side=tk.LEFT, anchor="nw")
        tk.Label(main, text="Relations", bg=proj.colors["background"], font=("Arial", 11, "bold")).pack()

        list_wrap = tk.Frame(main, bg=proj.colors["background"])
        list_wrap.pack()
        self.listbox = tk.Listbox(list_wrap, width=26, height=20, bg="white", exportselection=False, font=("Arial", 11))
        sb = tk.Scrollbar(list_wrap, orient=tk.VERTICAL, command=self.listbox.yview)
        self.listbox.configure(yscrollcommand=sb.set)
        self.listbox.pack(side=tk.LEFT, fill=tk.BOTH)
        sb.pack(side=tk.RIGHT, fill=tk.Y)

        self.set_reltype("rst")

    def set_reltype(self, rtype: str) -> None:
        self.reltype = rtype
        self.mono_btn.configure(relief=tk.SUNKEN if rtype == "rst" else tk.RAISED)
        self.multi_btn.configure(relief=tk.SUNKEN if rtype == "multinuc" else tk.RAISED)
        self.refresh()

    def refresh(self) -> None:
        self.listbox.delete(0, tk.END)
        for rel in self.proj.relations[self.reltype]:
            self.listbox.insert(tk.END, rel)
            
    def _default_rel_dir(self) -> str:
        root = Path(__file__).resolve().parent.parent
        rel_dir = root / "relation-sets"
        return str(rel_dir if rel_dir.is_dir() else root)

    def _load_rels(self) -> None:
        path = filedialog.askopenfilename(
        title="Load Relations File",
        initialdir=self._default_rel_dir(),
        filetypes=[("Relations Files", "*.rels *.rel *.txt"), ("All Files", "*.*")],
        parent=self,
        )
        if not path:
            return
        try:
            load_relations_master(self.proj, path)
            self.refresh()
            self.on_relations_changed()
        except Exception as exc:
            messagebox.showerror("Load Relations Error", f"Could not load relations:\n{exc}", parent=self)

    def _save_rels(self) -> None:
        if not self.proj.relations_file:
            self._save_rels_as()
            return
        try:
            save_relations_master(self.proj, self.proj.relations_file)
            self.on_relations_changed()
        except Exception as exc:
            messagebox.showerror("Save Relations Error", f"Could not save relations:\n{exc}", parent=self)

    def _save_rels_as(self) -> None:
        path = filedialog.asksaveasfilename(
        title="Save Relations File",
        initialdir=self._default_rel_dir(),
        defaultextension=".rel",
        filetypes=[("Relations Files", "*.rel *.rels *.txt"), ("All Files", "*.*")],
        parent=self,
        )
        if not path:
            return
        try:
            save_relations_master(self.proj, path)
            self.on_relations_changed()
        except Exception as exc:
            messagebox.showerror("Save Relations Error", f"Could not save relations:\n{exc}", parent=self)


##    def _load_rels(self) -> None:
##        path = filedialog.askopenfilename(
##            title="Load Relations File",
##            filetypes=[("Relations Files", "*.rels *.rel *.txt"), ("All Files", "*.*")],
##            parent=self,
##        )
##        if not path:
##            return
##        try:
##            load_relations_master(self.proj, path)
##            self.refresh()
##            self.on_relations_changed()
##        except Exception as exc:
##            messagebox.showerror("Load Relations Error", f"Could not load relations:\n{exc}", parent=self)
##
##    def _save_rels(self) -> None:
##        if not self.proj.relations_file:
##            self._save_rels_as()
##            return
##        try:
##            save_relations_master(self.proj, self.proj.relations_file)
##            self.on_relations_changed()
##        except Exception as exc:
##            messagebox.showerror("Save Relations Error", f"Could not save relations:\n{exc}", parent=self)
##
##    def _save_rels_as(self) -> None:
##        path = filedialog.asksaveasfilename(
##            title="Save Relations File",
##            defaultextension=".rel",
##            filetypes=[("Relations Files", "*.rel *.rels *.txt"), ("All Files", "*.*")],
##            parent=self,
##        )
##        if not path:
##            return
##        try:
##            save_relations_master(self.proj, path)
##            self.on_relations_changed()
##        except Exception as exc:
##            messagebox.showerror("Save Relations Error", f"Could not save relations:\n{exc}", parent=self)

    def _add_rel(self) -> None:
        raw = simpledialog.askstring("Add Relation", "Type in name of relation:", parent=self)
        if not raw:
            return
        name = capitalise_rel(raw).replace(" ", "-")
        if name in self.proj.relations["rst"] or name in self.proj.relations["multinuc"] or name == "Span":
            messagebox.showinfo("Duplicate", "Relation already exists.", parent=self)
            return
        self.proj.relations[self.reltype].append(name)
        self.proj.relations_modified = 1
        self.refresh()
        self.on_relations_changed()

    def _delete_rel(self) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        name = self.listbox.get(sel[0])
        if name == "???":
            messagebox.showinfo("Protected", "The '???' placeholder relation cannot be deleted.", parent=self)
            return
        in_use = any(n.relname == name for n in self.proj.nodes.values())
        if in_use and not messagebox.askyesno("In Use", f"Relation '{name}' is in use. Delete anyway?", parent=self):
            return
        self.proj.relations[self.reltype].remove(name)
        self.proj.relations_modified = 1
        self.refresh()
        self.on_relations_changed()

    def _rename_rel(self) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        old = self.listbox.get(sel[0])
        if old == "???":
            messagebox.showinfo("Protected", "The '???' placeholder relation cannot be renamed.", parent=self)
            return
        raw = simpledialog.askstring("Rename Relation", "New Relation Name?", initialvalue=old, parent=self)
        if not raw:
            return
        new = capitalise_rel(raw).replace(" ", "-")
        if new == old or new in self.proj.relations["rst"] or new in self.proj.relations["multinuc"] or new == "Span":
            return
        idx = self.proj.relations[self.reltype].index(old)
        self.proj.relations[self.reltype][idx] = new
        for node in self.proj.nodes.values():
            if node.relname == old:
                node.relname = new
        self.proj.relations_modified = 1
        self.refresh()
        self.on_relations_changed()

    def _move_rel(self, delta: int) -> None:
        sel = self.listbox.curselection()
        if not sel:
            return
        idx = sel[0]
        target = idx + delta
        items = self.proj.relations[self.reltype]
        if target < 0 or target >= len(items):
            return
        items[idx], items[target] = items[target], items[idx]
        self.proj.relations_modified = 1
        self.refresh()
        self.listbox.selection_set(target)
        self.listbox.see(target)



class StatsTab(tk.Frame):
    """Port of Stats.tcl (Relation distribution statistics tab)."""

    def __init__(self, parent: tk.Widget, proj: RSTProject) -> None:
        super().__init__(parent, bg=proj.colors["background"])
        self.proj = proj
        box = tk.Frame(self, bg=proj.colors["background"], padx=16, pady=12)
        box.pack(fill=tk.BOTH, expand=True)
        tk.Label(box, text="Relation Statistics", bg=proj.colors["background"], font=("Arial", 12, "bold")).pack(anchor="w")
        self.tree = ttk.Treeview(box, columns=("relation", "type", "count", "pct"), show="headings", height=18)
        for col, title, w in [("relation", "Relation", 180), ("type", "Type", 110), ("count", "Count", 80), ("pct", "Percent", 90)]:
            self.tree.heading(col, text=title)
            self.tree.column(col, width=w, anchor="w" if col in ("relation", "type") else "e")
        self.tree.pack(fill=tk.BOTH, expand=True, pady=6)

    def refresh(self) -> None:
        for row in self.tree.get_children():
            self.tree.delete(row)
        counts: dict[str, int] = {}
        for node in self.proj.nodes.values():
            if node.relname and node.relname != "Span":
                counts[node.relname] = counts.get(node.relname, 0) + 1
        total = sum(counts.values())
        for rel in sorted(counts.keys()):
            rtype = self.proj.relation_type(rel) or "rst"
            cnt = counts[rel]
            pct = f"{(100.0 * cnt / total):.1f}%" if total > 0 else "0.0%"
            self.tree.insert("", tk.END, values=(rel, rtype, cnt, pct))
