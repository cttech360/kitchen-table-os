# Use Kitchen Table on your phone and other devices, privately

[Tailscale](https://tailscale.com/) connects your own devices in a private network. Only devices signed in to your account are in it,
wherever they are. No ports are opened on your router and Kitchen Table is not visible to the internet.

1. Install Tailscale on the computer that runs Kitchen Table **and** on your phone, from <https://tailscale.com/download>. Sign in to the same
   account on both.
2. On the computer that runs Kitchen Table, in a terminal (on Linux with `sudo` in front):

   ```
   tailscale serve --bg 7940
   ```

   The first time it may show a link to switch on HTTPS for your network. Open it, agree, and run the command again.
   If it only complains about HTTPS, run `tailscale serve 7940` once without `--bg`: that shows the link.
3. It answers with an address like `https://my-computer.tail1234.ts.net`. Open that on your phone, with Tailscale switched on.
4. Put it on your home screen: on an iPhone, Share, then **Add to Home Screen**; on Android, the menu, then **Install app**. Open it from
   there and switch on notifications in Settings.

It keeps working after a restart. `tailscale serve status` shows it, and `tailscale serve --https=443 off` stops it.

## Good to know

- **Do not use `tailscale funnel`.** That is the command that opens something to the whole internet.
- The HTTPS certificate puts your computer's Tailscale name in a public list of certificates. The name only, not a way in. Rename the
  computer in Tailscale first if its name says too much.
- **Others in your Tailscale network can open Kitchen Table too**, and read your notes. If you share the network, put your own Tailscale email
  in `.env` as `KT_ALLOWED_USERS=you@example.com` and run `docker compose up -d`. For more control, use the access rules in the
  Tailscale admin page.
- Lost a phone? Remove it in the Tailscale admin page and it can no longer get in.
