---
name: setup
description: Set up Kitchen Table for the person at the keyboard - create their private notes folder (vault), fill it in through a short conversation, and optionally start the app. Use when they type /setup, or say they are new, want to get started, or want to install Kitchen Table.
---
# Set up Kitchen Table

You are helping someone who may never have used a terminal. Do the technical steps yourself, explain each in one plain
sentence, and ask one thing at a time. Work out whether this is Windows, macOS or Linux, and use commands that fit.

## 1. Say what will happen
In three or four sentences: Kitchen Table is a private folder of plain text notes (the vault), and optionally an app on their own
computer with a home page, to-dos, reminders and an assistant to talk to. The notes stay on their computer. What they ask an
AI tool, and the notes it needs for the answer, go to that AI service. Then ask: notes only, or notes and the app?

## 2. Create the vault
- Suggest a folder called `Vault` in their home folder. It must be outside this repository, so updates never touch their notes.
- If the chosen folder exists and is not empty, stop and ask. Never overwrite anything.
- Copy everything in `vault-template/` there, including the hidden `.claude` folder and `.gitignore`.
  Create an empty `os/projects/` in it as well, if it is missing.

## 3. Get to know them
Have a conversation, not a form. One question at a time, and any of them may be skipped:
1. What should I call you, and what do you do?
2. What are you working on right now, at work or at home? (Each real answer can become a project.)
3. What would make this week a good one?
4. Is there something you keep putting off or forgetting?
5. How do you like to be helped: short and direct, or with more explanation?

Then fill in `context/about-me.md`, `context/how-i-work.md` and `os/priorities.md`, and create one file per project in
`os/projects/` from `templates/project.md`, with one to three concrete next actions each. Write only what they told you and
remove the `TODO:` lines you replaced. Show them the result and ask what to correct.
Tell them not to share passwords, account numbers or other people's private matters; leave those out if they do.

## 4. The app, if they want it
1. Kitchen Table runs in Docker. Check with `docker compose version` and `docker info`. If it is missing, explain what it is in one sentence
   and point them to Docker Desktop (Windows, macOS) or Docker Engine (Linux) at https://docs.docker.com/get-started/get-docker/.
   They install it themselves; on Windows it may ask for a restart. Continue when `docker info` works.
2. Copy `.env.example` to `.env` and set `VAULT_DIR` to the vault, with forward slashes on Windows (`C:/Users/sam/Vault`).
   On Linux, also set `PUID` and `PGID` when `id -u` or `id -g` is not 1000. Never change the `127.0.0.1` in `compose.yaml`.
3. Run `docker compose up -d --build` in this folder. The first time takes a few minutes. Then open http://localhost:7940.
4. The assistant needs an Anthropic API key. Point them to https://platform.claude.com/ to make one, and mention that use is
   billed separately from a Claude subscription and that they can set a spending limit there. **They paste the key into the
   Settings page of the app. Never ask for it here, and never look for it in the data volume.** Everything else works without a key.
5. Voice is optional: Settings, Voice, Switch on. It downloads about 270 MB.
6. Recommend Tailscale for using Kitchen Table on their phone, and go through `docs/tailscale.md` with them if they want it now. Never suggest
   port forwarding, `tailscale funnel` or another way that puts Kitchen Table on the public internet: it has no password of its own.
7. For a server in the cloud, follow `docs/cloud.md`. If something fails, look at `docker compose logs --tail 50` and
   `docs/troubleshooting.md`.

## 5. Finish
Tell them the one habit to start with: open the vault folder in Claude Code and type `/morning` at the start of the day and
`/wrapup` at the end. Give the exact folder. Suggest that they back it up.
