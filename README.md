# Kitchen Table OS

A private home page for your life, with an assistant who knows your plans. Your notes, to-dos and history stay in ordinary text
files in one folder that is yours.

- **Your vault**: a folder of plain markdown notes, with a simple structure and three habits: a morning brief, an evening wrap-up
  and a weekly review.
- **The app**: this week's priorities, to-dos, projects, reminders, calendar and weather on one page, on your computer and phone.
- **The assistant**: ask by typing or talking, and it answers from your notes, adds to-dos and sets reminders. Every change has an
  Undo button. Choose **Norm**, easygoing and plain-spoken, or **Sterling**, a composed butler, or give it your own name.

You can use only the vault, or the vault and the app.

## Start

**With Claude Code** (easiest): download this folder, open it in Claude Code and type `/setup`. It asks a few questions, creates your
vault and helps with the rest.

**By yourself**, on Windows, macOS or Linux:

1. Install [Docker](https://docs.docker.com/get-started/get-docker/): Docker Desktop on Windows and macOS. Start it.
2. Copy `.env.example` to `.env`, and set `VAULT_DIR` to the folder for your notes, for example `C:/Users/you/Vault`.
3. In this folder, run `docker compose up -d --build`. The first time takes a few minutes.
4. Open <http://localhost:7940>. In Settings, add an [Anthropic API key](https://platform.claude.com/) for the assistant and switch on voice
   if you like. Everything except the assistant works without a key.

**Just looking?** `docker compose -f compose.demo.yaml up --build` runs it with the notes of a made-up person, on <http://localhost:7941>.

## On your phone, or on a server

Kitchen Table answers only on the computer it runs on. To reach it from your phone and other devices, use [Tailscale](docs/tailscale.md): a
private network between your own devices, free for personal use. Nothing is opened to the internet, and the microphone and
notifications work on your phone. The same goes for a [small cloud server](docs/cloud.md), if you have no computer that is always on.

**Never put Kitchen Table on the public internet.** It has no password; being unreachable is what protects your notes.

## What it costs, and what leaves your computer

- Kitchen Table is free. The assistant uses Claude, billed by Anthropic to your own API key. Set a spending limit there. Settings has a cheaper model.
- Goes out when you ask something: your question, what `context/` says about you, open to-dos and reminders, and the notes the
  assistant looks up for the answer. They go to Anthropic.
- Goes out only if you switch it on: the text of a notification, encrypted, through the notification service of your browser; a rough
  location to the US National Weather Service; a request to your calendar provider.
- Speech is recognized and spoken on your own computer. There is no tracking.

## Looking after it

- **Update**: `git pull`, then `docker compose up -d --build`. Your vault and settings stay.
- **Back up** the vault like any important folder. Settings, reminders and the voice are in a Docker volume called `kitchen-table-os_data`;
  `docker compose down` keeps it, `docker compose down -v` deletes it.
- **Start with the computer**: on Windows and macOS, switch on "Start Docker Desktop when you sign in". Kitchen Table then starts by itself.
- **Trouble**: see [docs/troubleshooting.md](docs/troubleshooting.md).

Limits for now: speech is English only, weather is for the United States only, and it is made for one person.

[MIT license](LICENSE). The parts it builds on are listed in [THIRD-PARTY.md](THIRD-PARTY.md).
