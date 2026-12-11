from __future__ import annotations
import os
import sys
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog
from typing import Dict, Optional

from rst_io import load_plain_text, load_rs3_file, save_relations_master, save_rs3_file
from rst_state import RSTProject
from rst_structurer import RSTStructurerCanvas
from rst_tabs import RelationsTab, SegmentTab, StatsTab
from rst_undo import UndoManager


class RSTToolMainWindow(tk.Tk):

    def __init__(self) -> None:
        super().__init__()
        self.proj = RSTProject()
        self.undo_mgr = UndoManager()
        self.current_tab = "structurer"

        bg = self.proj.colors["background"]
        btn_bg = self.proj.colors["buttons"]
        self.configure(bg=bg)
        self.title("rstdraw")
        self._set_app_icon()
        
        self.geometry("1120x740")
        self.minsize(820, 560)

#        os.chdir("../examples")

        self._build_menus()

        # Top mode/tab bar & file display bar (Interface.tcl)
        top_bar = tk.Frame(self, bg=bg, padx=6, pady=4)
        top_bar.pack(side=tk.TOP, fill=tk.X)

        self.tab_buttons: Dict[str, tk.Button] = {}
        for tab_id, label in [("segment", "Text"), ("structurer", "Structurer"), ("reledit", "Relations"), ("stats", "Statistics")]:
            b = tk.Button(top_bar, text=label, width=11, bg=btn_bg, font=("Arial", 11), command=lambda t=tab_id: self.switch_tab(t))
            b.pack(side=tk.LEFT, padx=2)
            self.tab_buttons[tab_id] = b

        self.rst_file_var = tk.StringVar(value="RST File: (none)")
        self.rel_file_var = tk.StringVar(value="Relations File: (embedded)")
        file_bar = tk.Frame(top_bar, bg=bg)
        file_bar.pack(side=tk.RIGHT, padx=6)
        tk.Label(file_bar, textvariable=self.rst_file_var, bg=bg, font=("Arial", 10)).pack(anchor="e")
        tk.Label(file_bar, textvariable=self.rel_file_var, bg=bg, font=("Arial", 10)).pack(anchor="e")

        # Main workspace container
        self.container = tk.Frame(self, bg=bg)
        self.container.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

        # 1. Structurer frame (Interface.tcl: make-structurer-frame + make-structurer-toolbar)
        self.struct_frame = tk.Frame(self.container, bg=bg)
        self._build_structurer_sidebar()
        self.struct_canvas = RSTStructurerCanvas(
            self.struct_frame,
            self.proj,
            on_structure_changed=self._on_structure_changed,
            on_status=lambda msg: self.status_var.set(msg),
            choose_relation_cb=self._choose_relation_dialog,
        )
        self.struct_canvas.on_mode_changed = self._set_struct_mode
        self.struct_canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(2, 6), pady=4)

        # 2. Text Segmenter, Relations Editor, and Statistics tabs
        self.segment_tab = SegmentTab(self.container, self.proj, on_segments_updated=self._on_structure_changed)
        self.relations_tab = RelationsTab(self.container, self.proj, on_relations_changed=self._refresh_header)
        self.stats_tab = StatsTab(self.container, self.proj)

        self.status_var = tk.StringVar(value="Ready")
        tk.Label(self, textvariable=self.status_var, bg=bg, anchor="w", relief=tk.SUNKEN, padx=8, pady=2).pack(side=tk.BOTTOM, fill=tk.X)

        self.protocol("WM_DELETE_WINDOW", self._quit_app)
        load_plain_text(self.proj, "Load an .rs3 file or import a text file to begin.")
        self.undo_mgr.clear_undo_stacks(self.proj)
        self.segment_tab.load_from_project()
        self.switch_tab("structurer")
        self._set_struct_mode("link")
        self._refresh_header()

    def _build_structurer_sidebar(self) -> None:
        bg = self.proj.colors["background"]
        btn_bg = self.proj.colors["buttons"]
        tbar = tk.Frame(self.struct_frame, bg=bg, padx=6, pady=6)
        tbar.pack(side=tk.LEFT, anchor="nw")

        tk.Label(tbar, text="Modes", fg="red", bg=bg, font=("Arial", 11, "bold")).pack(anchor="w")
        self.mode_buttons: Dict[str, tk.Button] = {}
        for mode_id, label in [("link", "Link"), ("unlink", "Unlink"), ("collapse/expand", "Collapse/Expand")]:
            b = tk.Button(tbar, text=label, width=14, bg=btn_bg, font=("Arial", 10), command=lambda m=mode_id: self._set_struct_mode(m))
            b.pack(pady=1)
            self.mode_buttons[mode_id] = b

        tk.Label(tbar, text="Actions", fg="red", bg=bg, font=("Arial", 11, "bold")).pack(anchor="w", pady=(10, 0))
        for mode_id, label in [("span", "Add Span"), ("multinuc", "Add MultiNuc")]:
            b = tk.Button(tbar, text=label, width=14, bg=btn_bg, font=("Arial", 10), command=lambda m=mode_id: self._set_struct_mode(m))
            b.pack(pady=1)
            self.mode_buttons[mode_id] = b

        self.undo_btn = tk.Button(tbar, text="Undo", width=14, bg=btn_bg, font=("Arial", 10), command=self._undo)
        self.redo_btn = tk.Button(tbar, text="Redo", width=14, bg=btn_bg, font=("Arial", 10), command=self._redo)
        self.undo_btn.pack(pady=(6, 1))
        self.redo_btn.pack(pady=1)

    def _build_menus(self) -> None:
        menubar = tk.Menu(self)
        mod = "Cmd" if sys.platform == "darwin" else "Ctrl"

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Load RST...", accelerator=f"{mod}+L", command=self._load_rst)
        file_menu.add_command(label="Save RST", accelerator=f"{mod}+S", command=self._save_rst)
        file_menu.add_command(label="Save RST As...", command=self._save_rst_as)
        file_menu.add_separator()
        file_menu.add_command(label="Import Text...", accelerator=f"{mod}+I", command=self._import_text)
        file_menu.add_command(label="Save Text As...", command=self._save_text)
        file_menu.add_separator()
        file_menu.add_command(label="Quit", accelerator=f"{mod}+Q", command=self._quit_app)
        menubar.add_cascade(label="File", menu=file_menu)

        opt_menu = tk.Menu(menubar, tearoff=0)
        opt_menu.add_command(label="Appearance Options...", command=self._appearance_options)
        menubar.add_cascade(label="Options", menu=opt_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(
            label="About rstdraw",
            command=lambda: messagebox.showinfo("About rstdraw", about_text, parent=self),
        )
        menubar.add_cascade(label="Help", menu=help_menu)

        # Hook into the native macOS application menu ("About rstdraw")
        self.createcommand(
            "tkAboutDialog",
            lambda: messagebox.showinfo("About RSTTool", about_text, parent=self),
        )
        self.config(menu=menubar)

        about_text = (
            "rstdraw\n"
            "December 2026\n"
            "Andrew Potter, with Google AI\n"
            "anpotter@icloud.com\n\n"
            "A Python 3 / Tkinter implementation based on Mick O'Donnell's RSTTool, supporting core Rhetorical Structure Theory (RST) segmentation, tree structuring, relation editing, statistics, and .rs3 / .rel file I/O.\n\n"
            "Note: Some classic RSTTool features (such as schemas, PostScript export, and corpus search) are omitted in this version.\n\n"
            "For bug reports, questions, or support regarding rstdraw, please contact Andrew Potter at anpotter@icloud.com."
        )


        # Hook into the native macOS application menu ("About rstdraw")
        self.createcommand(
            "tkAboutDialog",
            lambda: messagebox.showinfo("About rstdraw", about_text, parent=self),
        )
        self.config(menu=menubar)
        
        
        key_mod = "Command" if sys.platform == "darwin" else "Control"
        self.bind_all(f"<{key_mod}-l>", lambda e: self._load_rst())
        self.bind_all(f"<{key_mod}-s>", lambda e: self._save_rst())
        self.bind_all(f"<{key_mod}-i>", lambda e: self._import_text())
        self.bind_all(f"<{key_mod}-z>", lambda e: self._undo())
        self.bind_all(f"<{key_mod}-y>", lambda e: self._redo())
        self.bind_all(f"<{key_mod}-q>", lambda e: self._quit_app())

    def switch_tab(self, tab_id: str) -> None:
        if self.current_tab == "segment" and tab_id != "segment":
            self.segment_tab.sync_to_project()
        self.current_tab = tab_id
        for frame in (self.struct_frame, self.segment_tab, self.relations_tab, self.stats_tab):
            frame.pack_forget()
        for tid, btn in self.tab_buttons.items():
            btn.configure(relief=tk.SUNKEN if tid == tab_id else tk.RAISED)

        if tab_id == "segment":
            self.segment_tab.load_from_project()
            self.segment_tab.pack(fill=tk.BOTH, expand=True)
        elif tab_id == "structurer":
            self.struct_frame.pack(fill=tk.BOTH, expand=True)
            self.struct_canvas.redraw_rst()
        elif tab_id == "reledit":
            self.relations_tab.refresh()
            self.relations_tab.pack(fill=tk.BOTH, expand=True)
        elif tab_id == "stats":
            self.stats_tab.refresh()
            self.stats_tab.pack(fill=tk.BOTH, expand=True)

    def _set_struct_mode(self, mode: str) -> None:
        self.struct_canvas.mode = mode
        self.struct_canvas.current_sat = None
        for mid, btn in self.mode_buttons.items():
            btn.configure(relief=tk.SUNKEN if mid == mode else tk.RAISED)
        cursors = {"link": "sb_h_double_arrow", "unlink": "X_cursor", "collapse/expand": "sb_v_double_arrow"}
        self.struct_canvas.canvas.configure(cursor=cursors.get(mode, "top_side"))
        self.status_var.set(f"Mode: {mode}")

    def _on_structure_changed(self) -> None:
        self.undo_mgr.record_level(self.proj)
        self._refresh_header()

    def _refresh_header(self) -> None:
        rname = os.path.basename(self.proj.rst_file) if self.proj.rst_file else "Untitled"
        star = "*" if self.proj.changed else ""
        self.title(f"rstdraw - {rname}{star}")
        self.rst_file_var.set(f"RST File: {rname}{star}")
        rel_name = os.path.basename(self.proj.relations_file) if self.proj.relations_file else "(embedded)"
        self.rel_file_var.set(f"Relations File: {rel_name}")
        self.undo_btn.configure(state=tk.NORMAL if self.undo_mgr.can_undo() else tk.DISABLED)
        self.redo_btn.configure(state=tk.NORMAL if self.undo_mgr.can_redo() else tk.DISABLED)

    def _prompt_save_current_files(self) -> bool:
        if self.current_tab == "segment":
            self.segment_tab.sync_to_project()
        if self.proj.changed:
            ans = messagebox.askyesnocancel("Save Current Work?", "Save changes to current RST analysis?", parent=self)
            if ans is None:
                return False
            if ans is True and not self._save_rst():
                return False
        if self.proj.relations_file and self.proj.relations_modified:
            ans = messagebox.askyesnocancel("Save Relations File?", "Save changes to Relations file?", parent=self)
            if ans is None:
                return False
            if ans is True:
                save_relations_master(self.proj, self.proj.relations_file)
        return True

    def _quit_app(self) -> None:
        if self._prompt_save_current_files():
            self.destroy()

    def _load_rst(self) -> None:
        if not self._prompt_save_current_files():
            return
        path = filedialog.askopenfilename(
            title="Load RST",
            initialdir=self._default_dir(),
#            filetypes=[("RST Files", "*.rs3 *.rs2 *.xml"), ("All Files", "*.*")],
            filetypes=[("RST Files", "*.rs3 *.rst *.rs2 *.xml"), ("All Files", "*.*")],
            parent=self,
        )
        if not path:
            return
        try:
            load_rs3_file(self.proj, path)
            self.undo_mgr.clear_undo_stacks(self.proj)
            self.segment_tab.load_from_project()
            self.switch_tab("structurer")
            self._set_struct_mode("link")
            self._refresh_header()
        except Exception as exc:
            messagebox.showerror("Load Error", f"Could not load file:\n{exc}", parent=self)

    def _save_rst(self) -> bool:
        if self.current_tab == "segment":
            self.segment_tab.sync_to_project()
        if not self.proj.rst_file:
            return self._save_rst_as()
        try:
            save_rs3_file(self.proj, self.proj.rst_file)
            self.undo_mgr.mark_unedited(self.proj)
            self._refresh_header()
            return True
        except Exception as exc:
            messagebox.showerror("Save Error", f"Could not save file:\n{exc}", parent=self)
            return False


    def _save_rst_as(self) -> bool:
        raw_name = os.path.basename(self.proj.rst_file or self.proj.text_file or "untitled")
        stem = os.path.splitext(raw_name)[0]
        path = filedialog.asksaveasfilename(
            title="Save RST As",
            initialdir=self._default_dir(),
            initialfile=stem,
            defaultextension=".rs3",
            filetypes=[("RST Version IV.0", "*.rs3"), ("XML", "*.xml"), ("All Files", "*.*")],
            parent=self,
        )
        if not path:
            return False
        if not path.lower().endswith((".rs3", ".xml")):
            path += ".rs3"
        self.proj.rst_file = path
        return self._save_rst()

    def _import_text(self) -> None:
        if not self._prompt_save_current_files():
            return
        path = filedialog.askopenfilename(
            title="Import Text",
            initialdir=self._default_dir(),
            filetypes=[("Text Files", "*.txt"), ("All Files", "*.*")], parent=self)
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            raw = f.read()
        load_plain_text(self.proj, raw, file_path=path)
        self.undo_mgr.clear_undo_stacks(self.proj)
        self.segment_tab.load_from_project()
        self.switch_tab("segment")
        self._refresh_header()

    def _save_text(self) -> None:
        if self.current_tab == "segment":
            self.segment_tab.sync_to_project()
        path = filedialog.asksaveasfilename(
            title="Save Text As",
            initialdir=self._default_dir(),
            defaultextension=".txt",
            filetypes=[("Text Files", "*.txt")],
            parent=self)
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(self.proj.nodes[nid].text for nid in self.proj.text_nodes if nid in self.proj.nodes))

    def _undo(self) -> None:
        if self.undo_mgr.undo(self.proj):
            self.segment_tab.load_from_project()
            self.struct_canvas.redraw_rst()
            self._refresh_header()
            
    def _redo(self) -> None:
        if self.undo_mgr.redo(self.proj):
            self.segment_tab.load_from_project()
            self.struct_canvas.redraw_rst()
            self._refresh_header()


##    def _toggle_orientation(self) -> None:
##        self.proj.orientation = "vertical" if self.proj.orientation == "horizontal" else "horizontal"
##        self.struct_canvas.redraw_rst()

    def _choose_relation_dialog(self, scope: str, current: Optional[str]) -> Optional[str]:
        if scope == "rst":
            choices = list(self.proj.relations["rst"])
        elif scope == "multinuc":
            choices = list(self.proj.relations["multinuc"])
        else:
            choices = list(self.proj.relations["rst"]) + list(self.proj.relations["multinuc"])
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

        idx = choices.index(current) if current in choices else 0
        for item in choices:
            lb.insert(tk.END, item)
        lb.selection_set(idx)
        lb.see(idx)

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

    def _appearance_options(self) -> None:
        val = simpledialog.askinteger("Column Width", "Width of Text Columns:", initialvalue=self.proj.node_width, minvalue=60, maxvalue=300, parent=self)
        if val:
            self.proj.node_width = val
            self.struct_canvas.redraw_rst()

    def _default_dir(self) -> str:
        # If a file is already open, open dialogs in its directory
        current = self.proj.rst_file or self.proj.text_file
        if current:
            parent = os.path.dirname(os.path.abspath(current))
            if os.path.isdir(parent):
                return parent
        # Otherwise default to ../examples relative to src/main.py
        examples_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "examples"))
        if os.path.isdir(examples_dir):
            return examples_dir
        return os.getcwd()

    def _set_app_icon(self) -> None:
        icon_path = Path(__file__).resolve().parent / "rstdraw.png"
        if not icon_path.exists():
            return
        try:
            self._app_icon = tk.PhotoImage(file=str(icon_path))
            self.iconphoto(True, self._app_icon)
        except tk.TclError:
            pass

def main() -> None:
    app = RSTToolMainWindow()
    app.after(150, app._load_rst)
    app.mainloop()

if __name__ == "__main__":
    main()
