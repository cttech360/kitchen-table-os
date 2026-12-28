# When something does not work

Start with the log:

- Windows: `%LOCALAPPDATA%\KitchenTable\data\log.txt` (paste that into the address bar of a folder window)
- Mac: `~/Library/Application Support/KitchenTable/data/log.txt`. Linux: `~/.local/share/kitchen-table/data/log.txt`
- With Docker: `docker compose logs --tail 50`

| What you see | What to do |
|---|---|
| The installer stopped halfway | Run it again. It goes on where it can and never touches your notes. |
| Windows warns about an unknown publisher | The file has no paid certificate. **More info**, then **Run anyway**. |
| Uninstalling says Windows still uses files | Restart the computer and uninstall again. |
| Anything about Docker | Run `.\start.cmd check` or `./start.sh check`: it finds the usual causes and says what to do. |
| "`docker` is not recognized" right after installing it | Close all terminal windows, also VS Code, and open a new one. |
| "failed to connect to the docker API" or "Is the docker daemon running?" | Open Docker Desktop, accept its terms and wait for "Engine running". On Linux: `sudo systemctl enable --now docker`. |
| Docker Desktop mentions WSL | Run `wsl --update` in a terminal, then restart Windows. |
| "port is already allocated" | Put `KT_PORT=7950` in `.env`, run `docker compose up -d`, and use that number in the address (and in `tailscale serve`). |
| The page asks to create a vault, but you have one | `VAULT_DIR` in `.env` points somewhere else. On Windows write `C:/Users/you/Vault`, with forward slashes. Then `docker compose up -d`. |
| "Kitchen Table can not write in your notes folder" (Linux) | Put the numbers from `id -u` and `id -g` in `.env` as `PUID` and `PGID`, then `docker compose up -d`. |
| "Kitchen Table does not answer to this address" | Use `http://localhost:7940` on the computer itself and the `https://….ts.net` address elsewhere. Add a name in your own domain in Settings, **Phone and other devices**, on that computer. An IP address does not work, on purpose. |
| No microphone or notifications on the phone | They need the `https://….ts.net` address, see [tailscale.md](tailscale.md). On an iPhone, notifications also need the app on the home screen. |
| The API key was refused | Make a new one with the service you chose and paste it in Settings. A Claude, ChatGPT or Gemini subscription is not an API key. |
| ChatGPT sign-in is refused or never comes back | Do it at `http://localhost:7940` on the computer itself. OpenAI does not allow every account yet; use an API key then. See [ai.md](ai.md). |
| "I can't reach the model at …" | Start Ollama or LM Studio's server. On Linux it must listen on Docker's address, see [ai.md](ai.md). |
| A local model forgets things or answers nonsense | Raise its context length to 16,000 or more, or use a larger model. |
| Answers appear but nothing is heard | Settings, Voice: is it on, and does **Listen** make a sound? If not, check the volume, the chosen speakers, and that the browser tab is not muted. If it does, set **Typed questions** to **Answer aloud too**. |
| Voice fails or the container stops when it starts | Usually too little memory. Give Docker Desktop at least 2 GB, or leave voice off. |
| Times are wrong | Settings, Calendar and weather, Time zone. |
| A name is pronounced badly | Add it to `knowledge/assistant/pronunciation.md` in your vault. |
