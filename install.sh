#!/bin/sh
# Installs Kitchen Table on a Mac (Apple chip) or Linux, without Docker and without administrator rights:  sh install.sh
# Run it again to update.  sh install.sh uninstall  removes it and leaves your notes.
set -eu
SOURCE="https://github.com/kitchentableos/kitchen-table-os/archive/refs/heads/main.tar.gz"
UV="https://github.com/astral-sh/uv/releases/download/0.14.0"

say() { printf '  %s\n' "$1"; }
step() { printf '\n  %s\n' "$1"; }
stop_here() { printf '\n  %s\n\n' "$1" >&2; exit 1; }

case "$(uname -s) $(uname -m)" in
  "Darwin arm64") uv=uv-aarch64-apple-darwin sum=9f29a3f22aff771cb5695eb5e3f77e359177e6d09ea0278b0aa3928ec6b63fb1 ;;
  "Linux x86_64") uv=uv-x86_64-unknown-linux-gnu sum=5ef099434875a9c9178db4c6d058b829f9b0619aaf9258ee38dec848acc216b9 ;;
  "Linux aarch64") uv=uv-aarch64-unknown-linux-gnu sum=8c02faed8eca1fba99194a9ee56c4795ff78d894bb28559cc2898257d7a88fef ;;
  "Darwin x86_64") stop_here "On a Mac with an Intel chip, use Docker instead: ./start.sh" ;;
  *) stop_here "This works on Macs and on 64-bit Linux. Elsewhere, use Docker: ./start.sh" ;;
esac
if [ "$(uname -s)" = Darwin ]; then
  root="$HOME/Library/Application Support/KitchenTable"; icon="$HOME/Applications/Kitchen Table.app"
else
  root="${XDG_DATA_HOME:-$HOME/.local/share}/kitchen-table"; icon="${XDG_DATA_HOME:-$HOME/.local/share}/applications/kitchen-table.desktop"
fi
[ "$(id -u)" != 0 ] || stop_here "Run this as yourself, without sudo."
app="$root/app"; py="$root/env/bin/python"
tell() { if [ -x "$py" ] && [ -f "$app/kitchen/desktop.py" ]; then (cd "$app" && "$py" -m kitchen.desktop "$@"); fi; }
checksum() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | cut -d' ' -f1; }

if [ "${1:-}" = uninstall ]; then
  say "This removes Kitchen Table, its settings and saved keys. Your notes folder stays where it is."
  printf '  Remove it? [y/N] '; read -r a || a=n
  case "$a" in [Yy]*) ;; *) say "Nothing was changed."; exit 0 ;; esac
  tell stop; tell autostart off
  rm -rf "$root" "$icon"
  say "Removed."; exit 0
fi

echo
if [ -x "$py" ]; then say "Kitchen Table is already here. This updates it; your notes and settings stay."; else say "This installs Kitchen Table for you. It takes a few minutes and about 500 MB of disk space."; fi
mkdir -p "$root/bin"
step "1 of 4  Getting Kitchen Table"
here=$(cd "$(dirname "$0")" 2>/dev/null && pwd || echo /)
rm -rf "$root/app.new" "$root/unpacked"; mkdir -p "$root/app.new"
if [ ! -f "$here/kitchen/desktop.py" ] || [ ! -f "$here/uv.lock" ]; then
  mkdir "$root/unpacked"
  curl -fsSL "$SOURCE" -o "$root/app.tgz" || stop_here "Kitchen Table could not be downloaded. Check the internet connection, or ask the person who told you about it."
  tar xzf "$root/app.tgz" -C "$root/unpacked" --strip-components 1; rm "$root/app.tgz"; here="$root/unpacked"
fi
for n in kitchen vault-template docs pyproject.toml uv.lock start_quietly.py install.sh LICENSE THIRD-PARTY.md; do cp -R "$here/$n" "$root/app.new/"; done
rm -rf "$root/unpacked"

step "2 of 4  Getting the tool that installs its parts"
if [ "$(cat "$root/bin/uv.sum" 2>/dev/null)" != "$sum" ]; then
  curl -fsSL "$UV/$uv.tar.gz" -o "$root/bin/uv.tgz" || stop_here "The download failed. Check the internet connection, then run this again."
  [ "$(checksum "$root/bin/uv.tgz")" = "$sum" ] || { rm "$root/bin/uv.tgz"; stop_here "The download was damaged. Run this again."; }
  tar xzf "$root/bin/uv.tgz" -C "$root/bin" --strip-components 1; rm "$root/bin/uv.tgz"; echo "$sum" > "$root/bin/uv.sum"
fi

step "3 of 4  Installing. This is the long one, and many names scroll by"
tell stop || true
rm -rf "$app"; mv "$root/app.new" "$app"
export UV_PYTHON_INSTALL_DIR="$root/python" UV_CACHE_DIR="$root/cache" UV_PROJECT_ENVIRONMENT="$root/env" UV_NO_CONFIG=1 UV_PYTHON_PREFERENCE=only-managed
unset VIRTUAL_ENV || true
sync() { "$root/bin/uv" sync --frozen --no-dev --python 3.13 --project "$app" "$@"; }
sync --extra voice || { say "The voice parts did not install. Trying without them."; sync || stop_here "Installing did not finish. Check the internet connection and the free disk space, then run this again."; }
rm -rf "$root/cache"

step "4 of 4  Making the icon"
if [ "$(uname -s)" = Darwin ]; then
  rm -rf "$icon"; mkdir -p "$icon/Contents/MacOS" "$icon/Contents/Resources"
  sips -s format icns "$app/kitchen/static/icon-512.png" --out "$icon/Contents/Resources/icon.icns" >/dev/null 2>&1 || true
  cat > "$icon/Contents/Info.plist" <<'P'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>CFBundleName</key><string>Kitchen Table</string><key>CFBundleIdentifier</key><string>io.github.kitchentableos.app</string><key>CFBundleExecutable</key><string>open</string><key>CFBundleIconFile</key><string>icon</string><key>CFBundlePackageType</key><string>APPL</string><key>LSUIElement</key><true/></dict></plist>
P
  printf '#!/bin/sh\ncd "$HOME/Library/Application Support/KitchenTable/app" && exec ../env/bin/python -m kitchen.desktop\n' > "$icon/Contents/MacOS/open"
  chmod +x "$icon/Contents/MacOS/open"; where="in the Applications folder of your home folder, or with Spotlight"
else
  mkdir -p "$(dirname "$icon")"
  printf '[Desktop Entry]\nType=Application\nName=Kitchen Table\nComment=Your notes, plans and assistant\nExec="%s" "%s" open\nIcon=%s\nCategories=Office;\n' "$py" "$app/start_quietly.py" "$app/kitchen/static/icon-512.png" > "$icon"
  where="in your list of programs"
fi
echo
say "Done. Kitchen Table opens in your browser now. Next time, open it $where."
tell open || stop_here "It was installed but did not start. This file says why: $root/data/log.txt"
