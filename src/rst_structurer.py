from __future__ import annotations
import tkinter as tk
from tkinter import font as tkfont
from typing import Callable, Dict, Optional
from rst_state import RSTProject


class RSTStructurerCanvas(tk.Frame):
    """Faithful port of Mick O'Donnell's Layout.tcl, Draw.tcl, Structurer.tcl, and Enter.tcl."""

    def __init__(
        self,
        parent: tk.Widget,
        proj: RSTProject,
        on_structure_changed: Callable[[], None],
        on_status: Callable[[str], None],
        choose_relation_cb: Callable[[str, Optional[str]], Optional[str]],
    ) -> None:
        super().__init__(parent)
        self.proj = proj
        self.on_structure_changed = on_structure_changed
        self.on_status = on_status
        self.choose_relation_cb = choose_relation_cb

        self.mode: str = "link"  # "link", "unlink", "collapse/expand", "span", "multinuc"
        self.current_sat: Optional[int] = None
        self.shift_clicked: Optional[int] = None
        self.wtn: Dict[int, int] = {}

        self.canvas = tk.Canvas(self, bg="white", relief=tk.SUNKEN, highlightthickness=0)
        self.yscroll = tk.Scrollbar(self, orient=tk.VERTICAL, command=self.canvas.yview)
        self.xscroll = tk.Scrollbar(self, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=self.yscroll.set, xscrollcommand=self.xscroll.set)

        self.yscroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.xscroll.pack(side=tk.BOTTOM, fill=tk.X)
        self.canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.canvas.bind("<MouseWheel>", self._on_mousewheel)
        self.canvas.bind("<Shift-MouseWheel>", self._on_shift_mousewheel)
        self.canvas.bind("<ButtonPress-1>", self._on_button_press)
        self.canvas.bind("<ButtonRelease-1>", self._on_button_release)
        self.canvas.bind("<Shift-ButtonPress-1>", self._on_shift_press)

    def _on_mousewheel(self, event: tk.Event) -> None:
        self.canvas.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def _on_shift_mousewheel(self, event: tk.Event) -> None:
        self.canvas.xview_scroll(-1 if event.delta > 0 else 1, "units")

    def _get_font(self) -> tkfont.Font:
        return tkfont.Font(family=self.proj.font_family, size=self.proj.font_size)

    def clear_drawing(self) -> None:
        self.canvas.delete("all")
        self.wtn.clear()
        self.current_sat = None
        for node in self.proj.nodes.values():
            node.textwgt = None
            node.spanwgt = None
            node.arrowwgt = None
            node.labelwgt = None
            node.boxwgt = None
            node.collwgt = None

    def redraw_rst(self) -> None:
        """Exact port of layout-ssa / redraw-rst + Layout.tcl + Draw.tcl."""
        self.clear_drawing()
        if not self.proj.text_nodes and not self.proj.group_nodes:
            self.canvas.configure(scrollregion=(0, 0, 800, 600))
            return

        # 1. X-Layout: assign columns in document order to visible text nodes
        #    AND visible collapsed group nodes (so collapsed subtrees close the gap).
        xpos = self.proj.half_node_width + 30.0
        xincr = float(self.proj.node_width + 10)

        handled_collapsed: set[int] = set()
        for tid in self.proj.text_nodes:
            tnode = self.proj.nodes[tid]
            if tnode.visible == 1:
                tnode.xpos = xpos
                xpos += xincr
            else:
                curr = tnode.parent
                top_collapsed: Optional[int] = None
                while curr is not None and curr in self.proj.nodes:
                    anc = self.proj.nodes[curr]
                    if anc.visible == 1 and anc.collapsed_under == 1:
                        top_collapsed = curr
                    curr = anc.parent
                if top_collapsed is not None and top_collapsed not in handled_collapsed:
                    handled_collapsed.add(top_collapsed)
                    self.proj.nodes[top_collapsed].xpos = xpos
                    xpos += xincr

        for nid in self.proj.group_nodes:
            if nid not in handled_collapsed:
                self.proj.nodes[nid].xpos = -1.0
        for nid in self.proj.group_nodes:
            self._xlayout_group_node(nid)

        # 2. Y-Layout & Display pass (Layout.tcl: y-layout + Draw.tcl: show-rst)
        self._y_layout()
        self._show_rst()

        bbox = self.canvas.bbox("all")
        if bbox:
            self.canvas.configure(scrollregion=(0, 0, bbox[2] + 60, bbox[3] + 60))
        else:
            self.canvas.configure(scrollregion=(0, 0, 800, 600))

    def _xlayout_group_node(self, nid: int, _visited: Optional[set] = None) -> float:
        if _visited is None:
            _visited = set()
        node = self.proj.nodes[nid]
        if node.xpos != -1.0 or nid in _visited:
            return node.xpos
        _visited.add(nid)

        sumx = 0.0
        count = 0
        for cid in node.children:
            cnode = self.proj.nodes.get(cid)
            if cnode and cnode.visible == 1 and self.proj.group_relation_p(cnode.relname):
                cx = self._xlayout_group_node(cid, _visited)
                if cx != -1.0:
                    sumx += cx
                    count += 1
        _visited.remove(nid)
        node.xpos = (sumx / count) if count > 0 else (self.proj.half_node_width + 30.0)
        return node.xpos

    def _y_layout(self) -> None:
        """Exact port of y-layout & y-layout-node from Layout.tcl."""
        top_nodes = [
            nid for nid in (self.proj.group_nodes + self.proj.text_nodes)
            if self.proj.nodes[nid].parent is None
        ]
        for nid in top_nodes:
            if self.proj.nodes[nid].visible == 1:
                self.proj.nodes[nid].ypos = float(self.proj.y_top)
                self._display_node_text_only(nid)

        visited: set = set()

        def layout_children(nuc: int) -> None:
            if nuc in visited or nuc not in self.proj.nodes:
                return
            visited.add(nuc)
            nuc_node = self.proj.nodes[nuc]
            for cid in nuc_node.children:
                cnode = self.proj.nodes.get(cid)
                if not cnode or cnode.visible == 0:
                    continue
                if self.proj.group_relation_p(cnode.relname):
                    bbox = self.canvas.bbox(nuc_node.textwgt) if nuc_node.textwgt else None
                    bottom = float(bbox[3]) if bbox else (nuc_node.ypos + 18.0)
                    cnode.ypos = bottom + self.proj.y_incr
                else:
                    cnode.ypos = nuc_node.ypos
                self._display_node_text_only(cid)
                layout_children(cid)
            visited.remove(nuc)

        for tid in top_nodes:
            layout_children(tid)

    def _display_node_text_only(self, nid: int) -> None:
        node = self.proj.nodes[nid]
        if node.textwgt is not None:
            return
        xpos = node.xpos
        ypos = node.ypos + 2.0
        if self.proj.group_node_p(nid):
            color = self.proj.colors["span"]
            txt = self.proj.make_span_label(node.span)
        else:
            color = self.proj.colors["text"]
            txt = node.text

        wgt = self.canvas.create_text(
            xpos, ypos, text=txt, anchor=tk.N, justify=tk.CENTER,
            width=self.proj.node_width, fill=color, font=self._get_font(), tags=("nodes",),
        )
        node.textwgt = wgt
        self.wtn[wgt] = nid
        self.canvas.tag_bind(wgt, "<Enter>", lambda e, w=wgt: self._enter_widget(w))
        self.canvas.tag_bind(wgt, "<Leave>", lambda e, w=wgt: self._leave_widget(w))

    def _show_rst(self) -> None:
        for nid in self.proj.group_nodes + self.proj.text_nodes:
            node = self.proj.nodes[nid]
            if node.visible == 1:
                if node.textwgt is None:
                    self._display_node_text_only(nid)
                self._display_span(nid)
                self._display_arc(nid)
                if node.collapsed_under == 1:
                    self._display_collapsed(nid)

    def _display_span(self, nid: int) -> None:
        node = self.proj.nodes[nid]
        lm = self.proj.leftmost_visible(nid)
        rm = self.proj.rightmost_visible(nid)
        if lm is None or rm is None:
            return
        x1 = self.proj.nodes[lm].xpos - self.proj.half_node_width
        x2 = self.proj.nodes[rm].xpos + self.proj.half_node_width
        node.spanwgt = self.canvas.create_line(x1, node.ypos, x2, node.ypos, fill="black")

    def _display_arc(self, sat: int) -> None:
        snode = self.proj.nodes[sat]
        nuc = snode.parent
        if nuc is None or nuc not in self.proj.nodes:
            return
        nnode = self.proj.nodes[nuc]
        if nnode.textwgt is None:
            return

        reltype = self.proj.relation_type(snode.relname)
        color = self.proj.colors["relation"]
        satpnt = (snode.xpos, snode.ypos)
        bbox = self.canvas.bbox(nnode.textwgt)
        nucbot = ((bbox[0] + bbox[2]) / 2.0, float(bbox[3])) if bbox else (nnode.xpos, nnode.ypos + 18.0)

        fsize = self.proj.font_size
        yshift = fsize + (fsize / 2.0)

        if reltype == "span":
            snode.arrowwgt = self.canvas.create_line(nucbot[0], nucbot[1], satpnt[0], satpnt[1], fill="black")
            return
        elif reltype == "multinuc":
            snode.arrowwgt = self.canvas.create_line(nucbot[0], nucbot[1], satpnt[0], satpnt[1], fill="black")
            lbl_x, lbl_y = nucbot[0], satpnt[1] - yshift
        else:
            ncoords = self.canvas.coords(nnode.textwgt)
            nucpnt = (ncoords[0], ncoords[1] - 2.0)
            mid_x = (nucpnt[0] + satpnt[0]) / 2.0
            mid_y = (nucpnt[1] + satpnt[1]) / 2.0 - 20.0
            snode.arrowwgt = self.canvas.create_line(
                nucpnt[0], nucpnt[1], mid_x, mid_y, satpnt[0], satpnt[1],
                tags=("line",), joinstyle=tk.ROUND, smooth=True, arrow=tk.FIRST, fill="black",
            )
            lbl_x, lbl_y = mid_x, mid_y - yshift + 6.0

        snode.labelwgt = self.canvas.create_text(
            lbl_x, lbl_y, text=snode.relname, anchor=tk.N, justify=tk.CENTER,
            fill=color, font=self._get_font(), tags=(reltype,),
        )
        self.canvas.tag_bind(
            snode.labelwgt, "<ButtonRelease-1>", lambda e, s=sat: self._change_rel_label(s)
        )

    def _display_collapsed(self, nid: int) -> None:
        node = self.proj.nodes[nid]
        if node.textwgt is None:
            return
        bbox = self.canvas.bbox(node.textwgt)
        if not bbox:
            return
        midx = bbox[0] + (bbox[2] - bbox[0]) / 2.0
        y2 = bbox[3]
        node.collwgt = self.canvas.create_line(
            midx, y2, midx - 30, y2 + 20, midx + 30, y2 + 20, midx, y2, fill="black"
        )

    def _enter_widget(self, wgt: int) -> None:
        nid = self.wtn.get(wgt)
        if nid is None or not self._applicable_node_p(nid):
            return
        self._box_node(nid)

    def _leave_widget(self, wgt: int) -> None:
        nid = self.wtn.get(wgt)
        if nid is not None:
            self._unbox_node(nid)

    def _box_node(self, nid: int) -> None:
        node = self.proj.nodes.get(nid)
        if not node or node.boxwgt is not None or node.textwgt is None:
            return
        bbox = self.canvas.bbox(node.textwgt)
        if bbox:
            node.boxwgt = self.canvas.create_rectangle(bbox[0], bbox[1], bbox[2], bbox[3], outline="black")
            self.canvas.tag_raise(node.textwgt)

    def _unbox_node(self, nid: int) -> None:
        node = self.proj.nodes.get(nid)
        if node and node.boxwgt is not None:
            self.canvas.delete(node.boxwgt)
            node.boxwgt = None

    def _applicable_node_p(self, nid: int) -> bool:
        node = self.proj.nodes.get(nid)
        if not node:
            return False
        if self.mode == "link":
            if self.current_sat is None:
                return node.parent is None
            return nid != self.current_sat and not self.proj.circular_link_p(nid, self.current_sat)
        if self.mode == "unlink":
            return node.parent is not None
        if self.mode == "collapse/expand":
            return len(node.children) > 0
        return True

    def _clicked_node(self, event: tk.Event) -> Optional[int]:
        cx = self.canvas.canvasx(event.x)
        cy = self.canvas.canvasy(event.y)
        for item in reversed(self.canvas.find_overlapping(cx - 3, cy - 3, cx + 3, cy + 3)):
            if item in self.wtn:
                return self.wtn[item]
        return None

    def _on_shift_press(self, event: tk.Event) -> None:
        if self.mode == "link":
            self.shift_clicked = self._clicked_node(event)

    def _on_button_press(self, event: tk.Event) -> None:
        nid = self._clicked_node(event)
        if self.mode == "link":
            if self.shift_clicked is not None:
                self.current_sat = self.shift_clicked
                self.shift_clicked = None
                if nid is not None:
                    self._select_nucleus(nid)
            elif nid is not None:
                self._select_satelite(nid)

    def _on_button_release(self, event: tk.Event) -> None:
        nid = self._clicked_node(event)
        if self.mode == "link":
            if self.current_sat is not None and nid is not None and nid != self.current_sat:
                self._select_nucleus(nid)
        elif self.mode == "unlink" and nid is not None:
            self.unlink_node(nid)
        elif self.mode == "collapse/expand" and nid is not None:
            self.collapse_expand(nid)
        elif self.mode in ("span", "multinuc") and nid is not None:
            self.insert_node_over(nid, self.mode)

    def _select_satelite(self, sat: int) -> None:
        node = self.proj.nodes.get(sat)
        if not node or node.parent is not None:
            return
        self.current_sat = sat
        self._box_node(sat)
        self.on_status(f"Selected satellite {sat} — click or release on its nucleus.")

    def _select_nucleus(self, nuc: int) -> None:
        sat = self.current_sat
        self.current_sat = None
        if sat is None or sat == nuc or nuc not in self.proj.nodes or sat not in self.proj.nodes:
            self.redraw_rst()
            return
        if self.proj.circular_link_p(nuc, sat):
            self.on_status("Circular link prevented.")
            self.redraw_rst()
            return

        nuc_node = self.proj.nodes[nuc]
        if nuc_node.ntype == "multinuc":
            existing_multinuc = next(
                (
                    self.proj.nodes[c].relname
                    for c in nuc_node.children
                    if c in self.proj.nodes and self.proj.multinuc_relation_p(self.proj.nodes[c].relname)
                ),
                None,
            )
            if existing_multinuc:
                rel = self._choose_multinuc_or_rst(existing_multinuc)
            else:
                rel = self.choose_relation_cb("all", None)
        else:
            rel = self.choose_relation_cb("all", None)

        if not rel:
            self.redraw_rst()
            return

        self.link_nodes(nuc, sat, rel)
        self.on_structure_changed()
        self.redraw_rst()

    def _choose_multinuc_or_rst(self, existing_multinuc: str) -> Optional[str]:
        """Offer the group's existing multinuc relation plus all mononuclear rst relations."""
        choices = [existing_multinuc] + list(self.proj.relations["rst"])
        if not choices:
            return None
        dlg = tk.Toplevel(self)
        dlg.title("Select Relation")
        dlg.configure(bg=self.proj.colors["background"])
        dlg.transient(self)
        dlg.grab_set()
        result: list[Optional[str]] = [None]

        lb = tk.Listbox(dlg, width=28, height=16, bg="white", exportselection=False, font=("Arial", 11))
        sb = tk.Scrollbar(dlg, orient=tk.VERTICAL, command=lb.yview)
        lb.configure(yscrollcommand=sb.set)
        lb.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 0), pady=10)
        sb.pack(side=tk.LEFT, fill=tk.Y, pady=10)

        for item in choices:
            lb.insert(tk.END, item)
        lb.selection_set(0)

        def accept(_e=None) -> None:
            sel = lb.curselection()
            if sel:
                result[0] = choices[sel[0]]
            dlg.destroy()

        lb.bind("<Double-Button-1>", accept)
        dlg.bind("<Return>", accept)
        dlg.bind("<Escape>", lambda e: dlg.destroy())
        btn_col = tk.Frame(dlg, bg=self.proj.colors["background"], padx=10)
        btn_col.pack(side=tk.RIGHT, fill=tk.Y, pady=10)
        tk.Button(btn_col, text="OK", width=10, bg=self.proj.colors["buttons"], command=accept).pack(pady=4)
        tk.Button(btn_col, text="Cancel", width=10, bg=self.proj.colors["buttons"], command=dlg.destroy).pack(pady=4)
        self.wait_window(dlg)
        return result[0]

    def link_nodes(self, nuc: int, sat: int, rel: str) -> None:
        """Exact port of ur-link-nodes & link-nodes from Structurer.tcl."""
        nnode = self.proj.nodes[nuc]
        snode = self.proj.nodes[sat]

        # Case 1: Creating a new multinuc group from two non-multinuc nodes
        if self.proj.multinuc_relation_p(rel) and nnode.ntype != "multinuc":
            old_par = nnode.parent
            old_rel = nnode.relname
            grp = self.proj.new_group_node("multinuc")
            if old_par is not None and old_par in self.proj.nodes:
                pchildren = self.proj.nodes[old_par].children
                if nuc in pchildren:
                    pchildren[pchildren.index(nuc)] = grp
                self.proj.nodes[grp].parent = old_par
                self.proj.nodes[grp].relname = old_rel
            nnode.parent = grp
            nnode.relname = rel
            snode.parent = grp
            snode.relname = rel
            self.proj.nodes[grp].children = [nuc, sat]
            self.proj.recalculate_span(grp)
            return

##        # Case 2: If sat is already a nucleus (has children), wrap sat in a span node first
        if (
            self.proj.rst_relation_p(rel)
            and len(snode.children) > 0
            and snode.ntype not in ("multinuc", "span")
        ):
            sat_span_id = self.proj.new_group_node("span")
            sat_span_node = self.proj.nodes[sat_span_id]
            sat_span_node.children = [sat]
            snode.parent = sat_span_id
            snode.relname = "Span"
            self.proj.recalculate_span(sat_span_id)
            sat = sat_span_id
            snode = sat_span_node

        # Case 3: If nuc is already an rst-satellite, insert a span node over nuc
        if (
            self.proj.rst_relation_p(rel)
            and nnode.parent is not None
            and self.proj.rst_relation_p(nnode.relname)
            and nnode.ntype not in ("multinuc", "span")

        ):
            old_par = nnode.parent
            old_rel = nnode.relname
            span_id = self.proj.new_group_node("span")
            if old_par in self.proj.nodes:
                pchildren = self.proj.nodes[old_par].children
                if nuc in pchildren:
                    pchildren[pchildren.index(nuc)] = span_id
            self.proj.nodes[span_id].parent = old_par
            self.proj.nodes[span_id].relname = old_rel
            nnode.parent = span_id
            nnode.relname = "Span"
            self.proj.nodes[span_id].children = [nuc]

        # Attach sat directly to nuc (works for both multinuc members and rst satellites)
        snode.parent = nuc
        snode.relname = rel
        if sat not in nnode.children:
            nnode.children.append(sat)
        self.proj.recalculate_span(nuc)



    def unlink_node(self, sat: int) -> None:
        snode = self.proj.nodes.get(sat)
        if not snode or snode.parent is None:
            return
        par = snode.parent
        pnode = self.proj.nodes.get(par)
        snode.parent = None
        snode.relname = ""
        if pnode and sat in pnode.children:
            pnode.children.remove(sat)

        # Collapse redundant empty or single-child span/multinuc wrappers upward
        curr_par: Optional[int] = par
        while curr_par is not None and curr_par in self.proj.nodes:
            gp = self.proj.nodes[curr_par]
            if not self.proj.group_node_p(curr_par):
                self.proj.recalculate_span(curr_par)
                break

            gp.children = [c for c in gp.children if c in self.proj.nodes]
            next_par = gp.parent

            if len(gp.children) == 0:
                self._remove_group_node(curr_par)
                curr_par = next_par
            elif len(gp.children) == 1:
                only = gp.children[0]
                grel = gp.relname
                self.proj.nodes[only].parent = next_par
                self.proj.nodes[only].relname = grel if next_par is not None else ""
                if next_par is not None and next_par in self.proj.nodes:
                    gchildren = self.proj.nodes[next_par].children
                    if curr_par in gchildren:
                        gchildren[gchildren.index(curr_par)] = only
                    elif only not in gchildren:
                        gchildren.append(only)
                self._remove_group_node(curr_par)
                self.proj.recalculate_span(only)
                curr_par = next_par
            else:
                self.proj.recalculate_span(curr_par)
                break

        self.on_structure_changed()
        self.redraw_rst()

    def _remove_group_node(self, gid: int) -> None:
        gnode = self.proj.nodes.get(gid)
        if gnode and gnode.parent is not None and gnode.parent in self.proj.nodes:
            pchildren = self.proj.nodes[gnode.parent].children
            if gid in pchildren:
                pchildren.remove(gid)
        if gid in self.proj.group_nodes:
            self.proj.group_nodes.remove(gid)
        self.proj.nodes.pop(gid, None)
        if gid not in self.proj.unused_tags:
            self.proj.unused_tags.append(gid)

    def insert_node_over(self, nid: int, gtype: str) -> None:
        node = self.proj.nodes.get(nid)
        if not node:
            return
        old_par = node.parent
        old_rel = node.relname
        grp = self.proj.new_group_node(gtype)
        if old_par is not None and old_par in self.proj.nodes:
            pchildren = self.proj.nodes[old_par].children
            if nid in pchildren:
                pchildren[pchildren.index(nid)] = grp
            self.proj.nodes[grp].parent = old_par
            self.proj.nodes[grp].relname = old_rel
        node.parent = grp
        node.relname = "Span" if gtype == "span" else (self.proj.relations["multinuc"][0] if self.proj.relations["multinuc"] else "Joint")
        self.proj.nodes[grp].children = [nid]
        self.proj.recalculate_span(grp)
        self.on_structure_changed()
        self.redraw_rst()
        self.mode = "link"
        cb = getattr(self, "on_mode_changed", None)
        if cb:
            cb("link")

    def collapse_expand(self, nid: int) -> None:
        node = self.proj.nodes.get(nid)
        if not node or not node.children:
            return
        new_vis = 1 if node.collapsed_under == 1 else 0
        node.collapsed_under = 0 if new_vis == 1 else 1

        def set_vis(cid: int, vis: int, visited: set) -> None:
            if cid in visited or cid not in self.proj.nodes:
                return
            visited.add(cid)
            self.proj.nodes[cid].visible = vis
            if vis == 1 and self.proj.nodes[cid].collapsed_under == 1:
                return
            for sub in self.proj.nodes[cid].children:
                set_vis(sub, vis, visited)

        for cid in node.children:
            set_vis(cid, new_vis, set())
        self.redraw_rst()

    def _change_rel_label(self, sat: int) -> None:
      snode = self.proj.nodes.get(sat)
      if not snode or snode.parent is None:
          return
      pnode = self.proj.nodes.get(snode.parent)

      # Case 1: snode is an rst satellite attached to a multinuc parent (e.g., antithesis(1, list(2,3,4)))
      if pnode and pnode.ntype == "multinuc" and self.proj.rst_relation_p(snode.relname):
          existing_multinuc = next(
              (
                  self.proj.nodes[c].relname
                  for c in pnode.children
                  if c in self.proj.nodes and self.proj.multinuc_relation_p(self.proj.nodes[c].relname)
              ),
              None,
          )
          if existing_multinuc:
              new_rel = self._choose_multinuc_or_rst(existing_multinuc)
          else:
              new_rel = self.choose_relation_cb("rst", snode.relname)

          if not new_rel or new_rel == snode.relname:
              return
          # Whether the user picks another rst relation (e.g., concession) or absorbs sat into
          # the existing multinuc relation (e.g., list), only snode.relname changes.
          snode.relname = new_rel
          self.on_structure_changed()
          self.redraw_rst()
          return

      # Case 2: Standard multinuc member or rst satellite of a normal nucleus
      scope = "multinuc" if (pnode and pnode.ntype == "multinuc") else "rst"
      new_rel = self.choose_relation_cb(scope, snode.relname)
      if not new_rel or new_rel == snode.relname:
          return
      if scope == "multinuc" and pnode:
          for cid in pnode.children:
              if cid in self.proj.nodes and self.proj.multinuc_relation_p(self.proj.nodes[cid].relname):
                  self.proj.nodes[cid].relname = new_rel
      else:
          snode.relname = new_rel
      self.on_structure_changed()
      self.redraw_rst()


