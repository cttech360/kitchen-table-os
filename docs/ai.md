# Choose the AI behind the assistant

Kitchen Table works without an AI: notes, to-dos, reminders, calendar and weather are all there. The assistant needs one. Choose it in the app
under **Settings, The AI behind it**. You can switch whenever you like; your notes and the conversation stay.

| | What you need | What it costs | Where your question goes |
|---|---|---|---|
| **Claude** (recommended) | An API key from [platform.claude.com](https://platform.claude.com/) | Pay for what you use | Anthropic |
| **ChatGPT plan** | A ChatGPT account, no key | Counts toward your plan's usage | OpenAI |
| **OpenAI** | An API key from [platform.openai.com](https://platform.openai.com/api-keys) | Pay for what you use | OpenAI |
| **Gemini** | An API key from [aistudio.google.com](https://aistudio.google.com/apikey) | Free with limits, or pay for what you use | Google |
| **On your computer** (experimental) | A strong computer and a program such as Ollama | Nothing | Nowhere |

Kitchen Table was made and tuned with Claude. With each question go: what `context/` says about you, your open to-dos and reminders, and the
notes the assistant looks up for the answer.

**Keys are like passwords.** Paste them only into Settings, never into a chat, a note or `.env`. Set a spending limit on the provider's website.

## Can I use the subscription I already pay for?

- **ChatGPT: yes, if OpenAI allows it for your account.** See below.
- **Claude: not in this app.** Anthropic allows only an API key here. You can use your subscription on the notes themselves: open your
  vault folder in Claude Code and type `/morning`.
- **Gemini: not in this app.** Google allows only an API key here.

## ChatGPT plan

1. Open Kitchen Table **on the computer it runs on**, at `http://localhost:7940`. OpenAI does not send the sign-in back to another address.
2. Settings, **ChatGPT plan**, **Continue with ChatGPT**. Sign in and allow the use of your plan.
3. From then on it works on your phone and other devices too.

OpenAI calls this a preview, and it may refuse some accounts. An API key is the way out then. See or limit the usage at
[chatgpt.com/settings/usage](https://chatgpt.com/settings/usage).

On a server without a screen, borrow your own computer's browser for this: run `ssh -L 7940:127.0.0.1:7940 <user>@<server>` in a terminal, leave it
open, and go to `http://localhost:7940`. Stop Kitchen Table on your own computer first if it runs there too.

## Gemini

With **free** use, Google may use what you send to improve its products, and people may read it. Google itself says not to send personal
information that way. For your own notes, switch on billing for the key's project first.

## A model on your own computer

Expect slower answers and more mistakes than with the others. It needs a model that can use **tools**; without them it can not read your
notes. As a rough guide: 16 GB of memory for a small model, and a good graphics card or an Apple chip to make it pleasant.

**Ollama**
1. Install it from [ollama.com/download](https://ollama.com/download) and open it.
2. In Kitchen Table: Settings, **On your computer**. It finds Ollama by itself. Press **Get a model that fits**. That's all: it also gives the model
   enough memory for your notes.

In a test in December 2026 the model for normal computers got 4 to 5 of 6 everyday requests right, in 2 to 12 seconds each on a Mac mini. It sometimes
picks a wrong day or the wrong to-do, so look at the card that appears; every change has an Undo button.

To use another model, get one that lists "tools" and raise Ollama's context length to at least 16,000 in its settings. With less, it silently forgets
part of your notes. Models that "think" first can take minutes per answer.

**LM Studio**: load a model that supports tools, set its context length as above, and start the server in the Developer tab. Kitchen Table finds it too.

**With Docker on Linux**, Kitchen Table can not reach a program that listens only on `127.0.0.1`. Let Ollama listen on Docker's own address, which other computers can
not reach: run `sudo systemctl edit ollama`, add these lines, then `sudo systemctl restart ollama`.

```ini
[Service]
Environment="OLLAMA_HOST=172.17.0.1:11434"
Environment="OLLAMA_CONTEXT_LENGTH=16384"
```

If a firewall such as `ufw` is on, also: `sudo ufw allow from 172.16.0.0/12 to 172.17.0.1 port 11434 proto tcp`. In a terminal, Ollama then needs the same address: `OLLAMA_HOST=172.17.0.1:11434 ollama pull qwen3:4b-instruct`. Do not use `0.0.0.0`: that opens it to your whole network.

**Any other service** that speaks the OpenAI "chat completions" language works as well: type its address, ending in `/v1`, and its key. Your
questions then go to that service.
