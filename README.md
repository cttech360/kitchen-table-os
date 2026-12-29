# Kitchen Table OS

A private home page for your life, with an assistant who knows your plans. Your notes, to-dos and history stay in ordinary text
files in one folder that is yours.

- **Your vault**: a folder of plain markdown notes, with a simple structure and three habits: a morning brief, an evening wrap-up
  and a weekly review.
- **The app**: this week's priorities, to-dos, projects, reminders, calendar and weather on one page, on your computer and phone.
- **The assistant**: ask by typing or talking, and it answers from your notes, adds to-dos and sets reminders. Every change has an
  Undo button. Choose **Norm**, easygoing and plain-spoken, or **Sterling**, a composed butler, or give it your own name.

You can use only the vault, or the vault and the app.

## Install it on your own computer

No Docker, no administrator, nothing to type except on a Mac or Linux. It takes a few minutes and about 500 MB.

1. **Get this folder**: the green **Code** button, **Download ZIP**, and unpack it (on Windows: right-click, **Extract All**).
2. **Windows**: double-click **Install Kitchen Table**. If Windows warns about an unknown publisher, choose **More info**, **Run anyway**.
   **Mac (Apple chip) or Linux**: open a terminal in the folder and run `sh install.sh`.
3. **Your browser opens** and asks for your name, where to keep your notes, whether to talk out loud, and which AI to use. That's it.

From then on, use the **Kitchen Table** icon. To update, download the folder again and repeat step 2.

**On a Mac or Linux** you can also skip the folder, now and for every update:
`curl -fsSL https://raw.githubusercontent.com/kitchentableos/kitchen-table-os/main/install.sh | sh`

### Remove it

This removes the app, its settings and saved keys. Your notes folder always stays; delete it yourself if you want it gone too.

- **Windows**: Settings, **Apps**, **Installed apps**, **Kitchen Table**, **Uninstall**. A window asks if you are sure: type `y` and press Enter.
- **Mac**: `sh ~/Library/Application\ Support/KitchenTable/app/install.sh uninstall`
- **Linux**: `sh ~/.local/share/kitchen-table/app/install.sh uninstall`
- **Docker**: `docker compose down -v` in this folder, then delete the folder.

**Prefer to be guided?** Open the folder in Claude Code and type `/setup`. In Codex, Gemini CLI, Cursor or another AI tool, say:

> Read AGENTS.md and set up Kitchen Table with me.

**Which AI?** Everything else works without one, and you can switch in Settings.

| | You need |
|---|---|
| **Claude** (recommended) | An Anthropic API key |
| **ChatGPT plan** | Only your ChatGPT account, if OpenAI allows it (preview) |
| **OpenAI** | An OpenAI API key |
| **Gemini** | A Gemini API key. Read about free use first |
| **On your computer** (experimental) | [Ollama](https://ollama.com/download) and at least 8 GB of memory. The page finds it and gets a model that fits |

[docs/ai.md](docs/ai.md) compares cost and privacy. Voice can also be switched on or off later in Settings.

## Or with Docker

Best for a server or a computer that is always on, and the way for Macs with an Intel chip. `start.cmd` (Windows) or `./start.sh` checks for
[Docker](https://docs.docker.com/get-started/get-docker/), helps you get it, asks where to keep your notes and opens the page. Add `demo` to look
around with a made-up person's notes, `stop` to stop. You need 4 GB of memory and 5 GB of disk space.

## On your phone, or on a server

Kitchen Table answers only on the computer it runs on. To reach it from your phone and other devices, use [Tailscale](docs/tailscale.md): a
private network between your own devices, free for personal use. Nothing is opened to the internet, and the microphone and
notifications work on your phone. Settings, **Phone and other devices** shows the one command it takes. If you prefer NetBird or have your own domain, see
[docs/own-domain.md](docs/own-domain.md). The same goes for a [small cloud server](docs/cloud.md), if you have no computer that is always on.

**Never put Kitchen Table on the public internet.** It has no password; being unreachable is what protects your notes.

## What it costs, and what leaves your computer

- Kitchen Table is free. The AI service you choose bills you itself, or counts it toward your ChatGPT plan. With an API key, set a spending limit.
- Goes out when you ask something: your question, what `context/` says about you, open to-dos and reminders, and the notes the
  assistant looks up for the answer. They go to the service you chose, or nowhere with a model on your own computer.
- Goes out only if you switch it on: the text of a notification, encrypted, through the notification service of your browser; a rough
  location to the US National Weather Service; a request to your calendar provider.
- Speech is recognized and spoken on your own computer. There is no tracking.

## Looking after it

- **Back up** the notes folder like any important folder.
- **With Docker**: update with `git pull` (or a new ZIP over this folder) and start it again. Settings and the voice are in a Docker volume called
  `kitchen-table-os_data`; `docker compose down` keeps it, `docker compose down -v` deletes it.
- **Shared computer?** Anybody who can sign in to this computer while Kitchen Table runs can open its page.
- **Trouble**: see [docs/troubleshooting.md](docs/troubleshooting.md).
- **Found a security problem?** Please report it privately: [SECURITY.md](SECURITY.md).

Limits for now: speech is English only, weather is for the United States only, and it is made for one person.

[MIT license](LICENSE). The parts it builds on are listed in [THIRD-PARTY.md](THIRD-PARTY.md).
