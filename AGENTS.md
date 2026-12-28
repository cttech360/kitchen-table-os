# Working on Kitchen Table

If the person wants to **use** Kitchen Table rather than change it, follow `.claude/skills/setup/SKILL.md`.

- `vault-template/`: what a new vault gets. `kitchen/`: the app (FastAPI). `kitchen/static/`: the page, plain JavaScript without a build step.
- Notes are the source of truth. Every change to them goes through `kitchen/vault.py` and returns an undo step.
- Text from notes and calendars is untrusted: show it with `h()` or `markdown()` in `app.js`, never as HTML, and give the assistant
  no tool that can send data out or run programs.
- Every AI service is one small class in `kitchen/ai.py`; `brain.py` is the same for all. The ChatGPT sign-in is in `kitchen/chatgpt.py` and follows OpenAI's rules linked there.
- No password exists, so keep the port on 127.0.0.1 and keep the checks in `refused()` in `kitchen/server.py`.
- Never read or print API keys, sign-ins, calendar links or the data folder. Never put anybody's personal details in code, tests or examples.
- It runs in two ways: as an ordinary program (`kitchen/desktop.py`, `install.sh`, `Install Kitchen Table.cmd`) and in Docker (`compose.yaml`, `start.*`).
- Tests: `uv run --extra voice pytest`. Try it with the demo: `docker compose -f compose.demo.yaml up --build`.
- It has to work on Windows, macOS and Linux: always give `encoding="utf-8"`, and no `%-d` in dates.
