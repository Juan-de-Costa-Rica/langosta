# On a VPS

A VPS is a server you rent, like a DigitalOcean droplet or one from Hetzner. Langosta installs there like anywhere else,
and the smallest one is enough. Two things are different.

**Reddit may refuse it.** Reddit blocks some data centers and not others, and that changes. On December 24, 2026 a new
install made its list on GitHub's servers without a login. My own server at another company was blocked when I tried in November. So
try it: if there's no list after two minutes, that address is out of luck, or it
[wants a login](guide.md#when-reddit-asks-for-a-login). A computer at home is the safer bet.

**The whole internet can reach it.** Langosta has no password, so don't open its port. The steps below keep it closed.

## Install

1. Log in to your server and install Docker, if it isn't there yet:

       curl -fsSL https://get.docker.com | sh

2. Get Langosta, and let only the server itself open it. That's what the third line does, and you need it even with a
   firewall, because Docker goes around `ufw`:

       mkdir langosta && cd langosta
       curl -O https://raw.githubusercontent.com/Juan-de-Costa-Rica/langosta/main/compose.yaml
       echo "LISTEN_ON=127.0.0.1" > .env
       docker compose up -d

3. See if Reddit lets it in. After a minute this should say `refreshed`, with a number of posts:

       docker compose logs langosta

## Open it

**From one computer**, with nothing more to install. Run this at home and leave it open, then go to
<http://localhost:8080>:

    ssh -N -L 8080:localhost:8080 you@your-server

**From your phone and any browser**, with your own domain and a password. The guide has
[the steps](guide.md#your-own-domain-with-a-password), and nothing to install on your phone.

**Without a domain**, with [Tailscale](https://tailscale.com/kb/1017/install), a private network between your own devices.
Install it on the server and on your phone, then run this on the server:

    tailscale serve --bg 8080

It answers with an address that ends in `.ts.net`. Only your devices can open it.

## Or keep it at home

If you only want a VPS to read on the road, you don't need one. Run Langosta at home, where Reddit sees a normal home
connection, and [get in from anywhere](guide.md#away-from-home).
