# When something does not work

Start with the log: `docker compose logs --tail 50`.

| What you see | What to do |
|---|---|
| `docker` is not found, or "cannot connect to the Docker daemon" | Start Docker Desktop and wait until it says it is running. On Linux: `sudo systemctl start docker`. |
| "port is already allocated" | Put `KT_PORT=7950` in `.env`, run `docker compose up -d`, and use that number in the address (and in `tailscale serve`). |
| The page asks to create a vault, but you have one | `VAULT_DIR` in `.env` points somewhere else. On Windows write `C:/Users/you/Vault`, with forward slashes. Then `docker compose up -d`. |
| "Kitchen Table can not write in your notes folder" (Linux) | Put the numbers from `id -u` and `id -g` in `.env` as `PUID` and `PGID`, then `docker compose up -d`. |
| "Kitchen Table does not answer to this address" | Use `http://localhost:7940` on the computer itself and the `https://….ts.net` address elsewhere. An IP address does not work, on purpose. |
| No microphone or notifications on the phone | They need the `https://….ts.net` address, see [tailscale.md](tailscale.md). On an iPhone, notifications also need the app on the home screen. |
| The API key was refused | Make a new one at platform.claude.com and paste it in Settings. A Claude subscription is not an API key. |
| Voice fails or the container stops when it starts | Usually too little memory. Give Docker Desktop at least 2 GB, or leave voice off. |
| Times are wrong | Settings, Calendar and weather, Time zone. |
| A name is pronounced badly | Add it to `knowledge/assistant/pronunciation.md` in your vault. |
