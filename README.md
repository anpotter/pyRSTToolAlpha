# rstdraw Version IV (Alpha)

**rstdraw** is a Python 3 / Tkinter implementation of core Rhetorical Structure Theory (RST) annotation tools, based on Mick O'Donnell's classic **RSTTool**. It runs on macOS, Windows, and (hopefully) Linux using only Python's standard library—no third-party packages or compiled binaries required.

* **Author:** Andrew Potter, with Google AI (December 2026)
* **Support & Bug Reports:** anpotter@icloud.com *(Please direct questions and bug reports regarding rstdraw to Andrew Potter)

---

## Features Included

* **Text Segmentation (`Text` tab):** Interactive click-to-segment (`//`), Edit mode, automatic sentence and paragraph splitting, and custom delimiter splitting.

* **Tree Structuring (`Structurer` tab):** Mononuclear (`rst`) and multinuclear (`multinuc`) linking, span insertion, unlinking, subtree collapse/expand, and multi-level Undo/Redo.

* **Relation Set Editor (`Relations` tab):** Add, delete, rename, reorder, load, and save `.rel` relation sets.

* **Statistics (`Statistics` tab):** Relation frequency and percentage distribution summary.

* **File Compatibility:** Reads and writes classic `.rs3` / `.rst` XML files, `.rel` relation files, and plain `.txt` files.

### Omitted Features (vs. Classic RSTTool)

This Alpha release focuses on core annotation and tree-building workflows. The following classic RSTTool features are not included:

* Schemas
* PostScript / graphical tree export
* Corpus search / concordancing


## Platform Support

• macOS & Windows: Tested directly on macOS (Apple Silicon) and Windows 11 using standard Python 3 installations (Python 3.10+ with built-in Tkinter).

• Linux (Untested): A run_rstdraw.sh launcher is included, as pure Python 3 and Tkinter should run identically on Linux once the system Tk package (e.g., python3-tk on Debian/Ubuntu) is installed. However, the author does not currently have access to a Linux environment for testing; Linux users are welcome to try it and open an issue or reach out to collaborate on any platform-specific adjustments.


## Folder Structure

```text
rstdraw/
├── run_rstdraw.command     # macOS double-click / Terminal launcher
├── run_rstdraw.sh          # Linux / Unix shell launcher
├── run_rstdraw.bat         # Windows double-click / Command Prompt launcher
├── README.md                 # This guide
├── LICENSE.txt               # rstdraw & original RSTTool license notices
├── src/                      # Python 3 source code
│   ├── main.py
│   ├── rst_state.py
│   ├── rst_io.py
│   ├── rst_tabs.py
│   ├── rst_structurer.py
│   └── rst_undo.py
└── examples/                 # Sample .rs3, .txt, and .rel files
```

---

## Requirements

* **Python 3.10 or newer** with **Tkinter** enabled (included by default in standard macOS and Windows installers from [python.org](https://python.org)).

To verify your Python installation in a terminal or Command Prompt:
```bash
python3 --version
python3 -m tkinter
```
*(A small test window should pop up when running `python3 -m tkinter`.)*

---

## Quick Start

### macOS
1. Open the `rstdraw` folder in Finder.
2. simply double-click Install_rstdraw.command
  
   * *First-time macOS note:* Because the script was downloaded from the internet, macOS will block it on the first try. Click **Done**, open **System Settings → Privacy & Security**, scroll down to the **Security** section, and click **Open Anyway** next to `Install_rstdraw.command` *(or open Terminal in the folder and run `bash Install_rstdraw.command`)*.

### Windows
1. Open the `rstdraw` folder in File Explorer.
2. o new users simply double-click Install_rstdraw.vbs

### Linux
1. Open a terminal in the `rstdraw` directory.
2. Run:
   ```bash
   chmod +x run_rstdraw.sh
   ./run_rstdraw.sh
   ```

---

## License

See **`LICENSE.txt`** for full licensing details. `rstdraw` is distributed under open academic/research terms alongside Mick O'Donnell's original `RSTTool` license notice.