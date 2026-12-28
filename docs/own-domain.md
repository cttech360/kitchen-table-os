# Your own address, with Tailscale or NetBird

Most people do not need this. [Tailscale by itself](tailscale.md) already gives you a private `https://….ts.net` address, without a domain and in
a few minutes. Read on if you want an address such as `https://table.example.com`, or if you would rather use NetBird.

## Which of the two

| | Tailscale | NetBird |
|---|---|---|
| What it is | A private network between your own devices | The same |
| Private https address without a domain | Yes, one command | No. Use your own domain, as below |
| Can you run all of it yourself | The apps are its own; there is a separate open project, Headscale, for the server | Yes, all of it is open source |
| Free for personal use (December 2026) | 6 people, unlimited devices of their own | 5 people, 100 devices |
| Apps | Windows, Mac, Linux, iPhone, Android | The same |

**With NetBird, do not use its Reverse Proxy or `netbird expose` for Kitchen Table.** Those addresses are on the public internet, with at most a login in
front, and Kitchen Table has no password of its own. NetBird's private kind of address needs a proxy server of your own at the moment.

This page was written from the documentation of both. The web server part was tested; the whole of it with NetBird was not. Tell us what you find.

## How it works

Your domain points at the computer's address *inside* the private network. Anybody can look that number up, but only your own devices can reach it. A small
web server, [Caddy](https://caddyserver.com/), answers there, gets a real certificate, and passes everything on to Kitchen Table.

You need a domain (roughly $10 a year) whose DNS is at Cloudflare. For another provider, choose its module in step 4.

1. **The private network.** Install Tailscale or [NetBird](https://docs.netbird.io/get-started/install) on the computer that runs Kitchen Table and on your
   phone, and sign in to the same account on both. Look up the computer's address: `tailscale ip -4`, or "NetBird IP" in `netbird status`. It
   starts with `100.`
2. **The name.** At Cloudflare, add a DNS record: type `A`, name `table`, that address, and **DNS only** (the grey cloud).
3. **A key for certificates.** At Cloudflare, make an API token for this one domain with the permissions Zone, DNS, Edit and Zone, Zone, Read. Treat it like a
   password.
4. **Caddy.** On <https://caddyserver.com/download>, choose your system, tick `caddy-dns/cloudflare`, and download. Next to it, make a file called `Caddyfile`
   with your own name and address in it:

   ```
   table.example.com {
       bind 100.64.0.10
       reverse_proxy 127.0.0.1:7940
       tls {
           dns cloudflare {env.CLOUDFLARE_API_TOKEN}
       }
   }
   ```

   Keep the `bind` line: without it, everybody on your home network can open your notes. If Kitchen Table uses another number than 7940, you see it
   in the address on that computer.
5. **Tell Kitchen Table.** On that computer: Settings, **Phone and other devices**, **Your own address**: `table.example.com`.
6. **Start Caddy** in that folder, with the token in `CLOUDFLARE_API_TOKEN`: `caddy run`. Open `https://table.example.com` on your phone, with
   Tailscale or NetBird switched on. The first time, the certificate can take a minute.
7. **Keep it running.** Caddy's own guide shows how to start it with the computer: <https://caddyserver.com/docs/running>. It can only start after the
   private network is up.

## Who gets in

Everybody in your private network who can reach the computer can open Kitchen Table at this address. **Who may open it** in Settings only works with the
`ts.net` address, so leave it empty and limit it in the network itself:

- **NetBird**: Access Control. Its Default policy lets every device reach every other one; replace it with one that allows only your own devices.
- **Tailscale**: Access controls in the admin page.
