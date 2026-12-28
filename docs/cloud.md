# Run Kitchen Table on a small cloud server

Useful if you have no computer that is always on. It works the same on Google Compute Engine, Oracle Cloud and most others, on Intel, AMD
and ARM servers. Free offers change and may have too little memory, so check the provider's current terms and set a budget alert.

Your notes are then on a rented computer. If you would rather not have that, run Kitchen Table at home and use [Tailscale](tailscale.md).

For the assistant, choose Claude, OpenAI or Gemini with an API key, or your ChatGPT plan ([one extra step](ai.md#chatgpt-plan)). A small server is too weak for a local model.

**Size**: 2 GB of memory with voice, 1 GB without. 15 GB of disk. Ubuntu LTS is a good choice.

1. **Create the server** and connect with the provider's SSH button. In its firewall, allow nothing for Kitchen Table: no port 80, 443 or 7940.
2. **Install Tailscale**, following <https://tailscale.com/download/linux>, then `sudo tailscale up --ssh` and sign in.
3. From your own computer, check that `ssh <user>@<server name>` works over Tailscale. **Only then** remove the provider's rule that
   allows SSH (port 22) from everywhere. Keep the provider's console as a way back in.
4. **Install Docker**, following <https://docs.docker.com/engine/install/ubuntu/>.
5. **Get Kitchen Table** (`git clone` this repository), then in its folder: copy `.env.example` to `.env`, set `VAULT_DIR=/home/<user>/Vault`, and run
   `sudo docker compose up -d --build`.
6. `sudo tailscale serve --bg 7940` gives the private address for your devices.

Leave `127.0.0.1` in `compose.yaml`. Docker opens ports past Ubuntu's own firewall, so without it only the provider's firewall
would stand between your notes and the internet.

**Your notes on two computers**: to edit the vault at home as well, keep it in a private git repository or use a sync tool such as
Syncthing over Tailscale. **Back it up**: a server can disappear with your account.
