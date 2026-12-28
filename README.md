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

**1. Get it**

```
git clone https://github.com/cttech360/kitchen-table-os.git
cd kitchen-table-os
```

No git? Use the green **Code** button, **Download ZIP**, and unpack it.

**2. Let your AI tool set it up with you.** Open the folder in Claude Code and type `/setup`. In Codex, Gemini CLI, Cursor or another AI tool that can
work in a folder, say:

> Read AGENTS.md and set up Kitchen Table with me.

It checks what is missing, creates your notes folder, fills it in through a short conversation, starts the app and helps you choose an AI.

**Or start it yourself:**

| | Start it | Just look around first |
|---|---|---|
| **Windows** | Double-click `start.cmd` | `.\start.cmd demo` in a terminal |
| **macOS, Linux** | `./start.sh` in a terminal | `./start.sh demo` |

The script does the rest: it checks for [Docker](https://docs.docker.com/get-started/get-docker/) and tells you how to get it (on Windows it
can install it for you), starts it, asks where to keep your notes, and opens the page at <http://localhost:7940>. The first time takes a few
minutes. The look-around version uses a made-up person's notes and changes nothing.

**3. Choose the AI for the assistant**, in Settings. Everything else works without one.

| | You need |
|---|---|
| **Claude** (recommended) | An Anthropic API key |
| **ChatGPT plan** | Only your ChatGPT account, if OpenAI allows it (preview) |
| **OpenAI** | An OpenAI API key |
| **Gemini** | A Gemini API key. Read about free use first |
| **On your computer** (experimental) | Ollama or LM Studio, and a strong computer |

[docs/ai.md](docs/ai.md) compares cost and privacy and explains each one. Voice is a switch in Settings.

What you need: Windows 10 or 11, macOS, or Linux, with 4 GB of memory or more and about 5 GB of free disk space. On Windows, Docker may ask
for a restart, and it uses a part of Windows called WSL that it sets up itself.

## On your phone, or on a server

Kitchen Table answers only on the computer it runs on. To reach it from your phone and other devices, use [Tailscale](docs/tailscale.md): a
private network between your own devices, free for personal use. Nothing is opened to the internet, and the microphone and
notifications work on your phone. The same goes for a [small cloud server](docs/cloud.md), if you have no computer that is always on.

**Never put Kitchen Table on the public internet.** It has no password; being unreachable is what protects your notes.

## What it costs, and what leaves your computer

- Kitchen Table is free. The AI service you choose bills you itself, or counts it toward your ChatGPT plan. With an API key, set a spending limit.
- Goes out when you ask something: your question, what `context/` says about you, open to-dos and reminders, and the notes the
  assistant looks up for the answer. They go to the service you chose, or nowhere with a model on your own computer.
- Goes out only if you switch it on: the text of a notification, encrypted, through the notification service of your browser; a rough
  location to the US National Weather Service; a request to your calendar provider.
- Speech is recognized and spoken on your own computer. There is no tracking.

## Looking after it

- **Update**: `git pull` (or unpack a new ZIP over this folder), then start it again the same way. Your notes and settings stay.
- **Stop**: `.\start.cmd stop` or `./start.sh stop`.
- **Back up** the vault like any important folder. Settings, reminders and the voice are in a Docker volume called `kitchen-table-os_data`;
  `docker compose down` keeps it, `docker compose down -v` deletes it.
- **Start with the computer**: on Windows and macOS, switch on "Start Docker Desktop when you sign in". Kitchen Table then starts by itself.
- **Trouble**: see [docs/troubleshooting.md](docs/troubleshooting.md).

Limits for now: speech is English only, weather is for the United States only, and it is made for one person.

[MIT license](LICENSE). The parts it builds on are listed in [THIRD-PARTY.md](THIRD-PARTY.md).
