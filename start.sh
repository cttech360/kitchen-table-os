#!/bin/sh
# Kitchen Table for macOS and Linux:  ./start.sh  [demo | stop | check]
cd "$(dirname "$0")" || exit 1
mac=""; [ "$(uname)" = Darwin ] && mac=1
link="https://docs.docker.com/engine/install/"; [ "$mac" ] && link="https://docs.docker.com/desktop/setup/install/mac-install/"

good() { printf '  [ok] %s\n' "$1"; }
stop_here() { printf '\n%s\n' "$1" >&2; exit 1; }

get_ready() {
  if ! command -v docker >/dev/null 2>&1; then
    stop_here "Kitchen Table runs in Docker, which is not on this computer yet.
Install it from $link and run this again."
  fi
  good "Docker is installed"
  if ! why=$(docker info 2>&1 >/dev/null); then
    case "$why" in *"permission denied"*)
      stop_here "Docker is there, but your user may not use it yet. Run this, sign out and in again, then run this again:
  sudo usermod -aG docker \"\$USER\"
(People in the docker group can control the whole computer, so only add yourself.)" ;;
    esac
    if [ "$mac" ]; then
      open -a Docker 2>/dev/null || open -a OrbStack 2>/dev/null
      printf '  Docker is starting. The first time it asks you to accept its terms. Waiting'
      i=0; while [ $i -lt 100 ] && ! docker info >/dev/null 2>&1; do printf .; sleep 3; i=$((i + 1)); done; echo
      docker info >/dev/null 2>&1 || stop_here "Docker did not start. Look at its window, do what it asks, then run this again."
    else
      stop_here "Docker is not running. Start it with:  sudo systemctl enable --now docker
Then run this again."
    fi
  fi
  docker compose version >/dev/null 2>&1 || stop_here "Docker Compose is missing. Install the package docker-compose-plugin, see $link"
  good "Docker is running"
}

ask_folder() {
  [ -f .env ] && return
  printf '\nYour notes are kept in an ordinary folder. Press Enter for %s, or type another one.\nFolder: ' "$HOME/Vault"
  read -r f || f=""
  [ "$f" ] || f="$HOME/Vault"
  case "$f" in "~"/*) f="$HOME/${f#"~/"}" ;; /*) ;; *) f="$HOME/$f" ;; esac
  mkdir -p "$f" || stop_here "That folder could not be made. Run this again and choose another one."
  { echo "# More choices: .env.example"; printf "VAULT_DIR='%s'\n" "$(printf %s "$f" | sed "s/'/\\\\'/g")"; [ "$mac" ] || printf 'PUID=%s\nPGID=%s\n' "$(id -u)" "$(id -g)"; } > .env
  good "Notes: $f"
}

up() {
  printf '\nBuilding and starting. The first time this takes a few minutes.\n'
  docker compose -f "$1" up -d --build || stop_here "That did not work. If it says a port is taken, put  KT_PORT=7950  in the file .env and run this again. Otherwise look in docs/troubleshooting.md."
  i=0
  while [ $i -lt 60 ]; do
    if docker compose -f "$1" exec -T "$3" /app/.venv/bin/python -c "import urllib.request as u;u.urlopen('http://127.0.0.1:7940/healthz',timeout=3)" >/dev/null 2>&1; then
      good "Kitchen Table is open at http://localhost:$2"
      if [ "$mac" ]; then open "http://localhost:$2"; elif [ "$DISPLAY$WAYLAND_DISPLAY" ]; then xdg-open "http://localhost:$2" >/dev/null 2>&1; fi
      return 0
    fi
    sleep 1; i=$((i + 1))
  done
  docker compose -f "$1" logs --tail 20
  stop_here "It started but does not answer. The lines above say why; docs/troubleshooting.md may help."
}
port() { p=$(sed -n 's/^ *KT_PORT *= *//p' .env 2>/dev/null | tail -1 | tr -d "\"' "); echo "${p:-7940}"; }

case "${1:-start}" in
  start) get_ready; ask_folder; up compose.yaml "$(port)" kitchen-table; echo "  It keeps running, also after a restart. To stop it:  ./start.sh stop" ;;
  demo) get_ready; up compose.demo.yaml 7941 kitchen-table-demo; echo "  This is a made-up person's page. When you are done:  ./start.sh stop" ;;
  stop) get_ready; docker compose -f compose.demo.yaml down; [ -f .env ] && docker compose -f compose.yaml down; echo "Stopped. Your notes and settings are kept." ;;
  check) get_ready; echo "Everything needed is here." ;;
  *) printf '  ./start.sh         start Kitchen Table\n  ./start.sh demo    look around with a made-up person'"'"'s notes\n  ./start.sh stop    stop both\n  ./start.sh check   only check what is needed\n' ;;
esac
