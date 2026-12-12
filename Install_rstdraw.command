#!/usr/bin/env bash
set -euo pipefail
APP_DIR="(cd "(dirname "$0")" && pwd)"
MAIN_PY="$APP_DIR/src/main.py"
PNG_ICON="$APP_DIR/src/rstdraw.png"
if [ ! -f "$MAIN_PY" ]; then
osascript -e 'display dialog "Please extract the downloaded ZIP archive before running Install_rstdraw.command." buttons {"OK"} default button "OK" with icon caution with title "rstdraw Setup"'
exit 1
fi

# Find Python 3 with working tkinter
PYTHON_BIN=""
for candidate in 
"/opt/homebrew/bin/python3" 
"/usr/local/bin/python3" 
"/Library/Frameworks/Python.framework/Versions/Current/bin/python3" 
"$(command -v python3 2>/dev/null || true)"; do
if [ -n "\(candidate" ] && [ -x "\)candidate" ]; then
if "$candidate" -c "import tkinter" >/dev/null 2>&1; then
PYTHON_BIN="$candidate"
break
fi
fi
done
if [ -z "$PYTHON_BIN" ]; then
CHOICE=$(osascript -e 'button returned of (display dialog "Python 3 with Tkinter was not found on this Mac.\n\nrstdraw requires Python 3.10 or newer (from python.org).\n\nWould you like to open python.org/downloads now?" buttons {"Cancel", "Open Download Page"} default button "Open Download Page" with icon caution with title "rstdraw Setup")' || true)
if [ "$CHOICE" = "Open Download Page" ]; then
open "python.org"
fi
exit 1
fi

# Create ~/Applications/rstdraw.app bundle
USER_APPS="$HOME/Applications"
APP_BUNDLE="$USER_APPS/rstdraw.app"
MACOS_DIR="$APP_BUNDLE/Contents/MacOS"
RES_DIR="$APP_BUNDLE/Contents/Resources"
mkdir -p "\(MACOS_DIR" "\)RES_DIR"
cat > "$APP_BUNDLE/Contents/Info.plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>EOF
cat > "$MACOS_DIR/rstdraw" <<EOF
#!/usr/bin/env bash
cd "$APP_DIR"
exec "\(PYTHON_BIN" "\)MAIN_PY"
EOF
chmod +x "$MACOS_DIR/rstdraw"

# Build .icns icon from src/rstdraw.png using built-in macOS sips + iconutil
if [ -f "$PNG_ICON" ]; then
TMP_ICONSET="$(mktemp -d)/rstdraw.iconset"
mkdir -p "$TMP_ICONSET"
sips -z 16 16     "\(PNG_ICON" --out "\)TMP_ICONSET/icon_16x16.png"      >/dev/null 2>&1 || true
sips -z 32 32     "\(PNG_ICON" --out "\)TMP_ICONSET/icon_16x16@2x.png"   >/dev/null 2>&1 || true
sips -z 32 32     "\(PNG_ICON" --out "\)TMP_ICONSET/icon_32x32.png"      >/dev/null 2>&1 || true
sips -z 64 64     "\(PNG_ICON" --out "\)TMP_ICONSET/icon_32x32@2x.png"   >/dev/null 2>&1 || true
sips -z 128 128   "\(PNG_ICON" --out "\)TMP_ICONSET/icon_128x128.png"    >/dev/null 2>&1 || true
sips -z 256 256   "\(PNG_ICON" --out "\)TMP_ICONSET/icon_128x128@2x.png" >/dev/null 2>&1 || true
sips -z 256 256   "\(PNG_ICON" --out "\)TMP_ICONSET/icon_256x256.png"    >/dev/null 2>&1 || true
sips -z 512 512   "\(PNG_ICON" --out "\)TMP_ICONSET/icon_256x256@2x.png" >/dev/null 2>&1 || true
iconutil -c icns "\(TMP_ICONSET" -o "\)RES_DIR/rstdraw.icns" >/dev/null 2>&1 || true
rm -rf "(dirname "TMP_ICONSET")"
fi
touch "$APP_BUNDLE"
LAUNCH=$(osascript -e 'button returned of (display dialog "rstdraw.app has been installed in your Applications folder!\n\nYou can now launch rstdraw anytime from Spotlight (Cmd+Space) or ~/Applications.\n\nWould you like to open rstdraw now?" buttons {"Done", "Launch rstdraw"} default button "Launch rstdraw" with icon note with title "rstdraw Setup Complete")' || true)
if [ "$LAUNCH" = "Launch rstdraw" ]; then
open "$APP_BUNDLE"
fi
