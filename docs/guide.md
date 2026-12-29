# Everyday use

Installed? Good. Here is the rest, in no special order. Run every command in your `langosta` folder.

## Day to day

It runs in the background, gets new posts by itself, and comes back whenever Docker does. On Docker Desktop, turn on
"Start Docker Desktop when you sign in to your computer" in the settings.

| To | Run |
|---|---|
| Update | the `curl` line [from the install](../README.md#install) again, then `docker compose pull`, then `docker compose up -d`. It replaces `compose.yaml`, so keep your own changes in `.env` |
| Stop it, and keep your data | `docker compose down` |
| Start it again, or use a changed `.env` | `docker compose up -d` |
| See what it is doing | `docker compose logs -f` |
| Remove it and all its data | `docker compose down --volumes --rmi all`, then delete the folder |

## On your phone and other devices

Anything on your home network can open it. Go to `http://` + the address of the computer it runs on + `:8080`, for example
`http://192.168.1.20:8080`.

To find that address, on the computer it runs on:

- Windows: run `ipconfig` and look for "IPv4 Address".
- Mac: System Settings, Wi-Fi, then Details next to your network.
- Linux: run `hostname -I` and take the first one.

Nothing there? Check that your phone is on the same network, that the computer is awake, and that its firewall lets port
8080 in.

There's no password. Anyone on your network can see your list and change the settings, but nobody can post or vote with
it, it only reads. If you want it on that one computer only, put `LISTEN_ON=127.0.0.1` in `.env` and run
`docker compose up -d`.

## Away from home

Langosta has no password, so don't open its port to the internet. Any of these three gets you in from anywhere:

- **A VPN into your home.** Many routers can do it: look for "VPN" or "WireGuard" in the settings of yours. Turn it on, add your
  phone, and the same `http://192.168.1.20:8080` works on the road.
- **Your own domain, with a password.** Nothing to install on your phone, and it works in any browser. The steps are
  [below](#your-own-domain-with-a-password).
- **A private network app**, like [Tailscale](https://tailscale.com/kb/1017/install), if your router has no VPN. Put it on the
  computer and on your phone, and open `http://` + the address it gives the computer + `:8080`.

## Your own domain, with a password

This puts [Caddy](https://caddyserver.com/) in front of Langosta. It asks for a name and a password, and gets the HTTPS
certificate by itself. You need a domain, and ports 80 and 443 have to reach the computer: at home, forward both to it in your
router, and on a rented server, open them in its firewall. Some home connections can't be reached from outside at all. Then a
private network app is the way.

1. Point a name at your public address with your domain's DNS. That's the one a "what is my IP" page shows you. If it changes
   now and then, as many at home do, turn on dynamic DNS in your router. I use `reddit.example.org` here.
2. Pick a password. This asks for it and prints a long code that starts with `$2a$`:

       docker run --rm -it caddy:2 caddy hash-password

3. In your `langosta` folder, make a file named `Caddyfile`, with your own name, user and code. The 8080 stays, even if you use
   another port. In Notepad, pick "All files" when you save, or it adds `.txt`. In TextEdit, pick Format, Make Plain Text first.

       reddit.example.org {
           basic_auth {
               me PUT-THE-CODE-HERE
           }
           reverse_proxy langosta:8080
       }

4. Next to it, make `compose.override.yaml`. Updates leave this file alone:

       services:
         caddy:
           image: caddy:2
           restart: unless-stopped
           ports: ["80:80", "443:443"]
           volumes:
             - ./Caddyfile:/etc/caddy/Caddyfile:ro
             - caddy:/data
       volumes:
         caddy:

5. Put these two lines in `.env`. The second one closes the way around the password:

       ALLOWED_HOSTS=reddit.example.org
       LISTEN_ON=127.0.0.1

6. Run `docker compose up -d` and open `https://reddit.example.org`. If you change the `Caddyfile` later, run
   `docker compose restart caddy`, or nothing happens.

At home, leave `LISTEN_ON` out if you also want to open it on your own network without the password.

## Another port

Port 8080 already taken? Put `PORT=8090` (or whatever is free) in a file named `.env` next to `compose.yaml` and start it
again. Then use that number wherever I say 8080. This makes the file:

- Windows: `Add-Content .env "PORT=8090"`. Notepad likes to call it `.env.txt`, and then it doesn't work.
- Mac or Linux: `echo "PORT=8090" >> .env`

## Settings

Topics, subs, hidden words and how the list looks are all on the Settings page, and you can save a backup there. The rest
goes in `.env` next to `compose.yaml`, one `NAME=value` per line:

| Variable | What it does |
|---|---|
| `TZ` | Your time zone, for example `Europe/Madrid`. You only need it if the date on the list is off, because some private browsers hide yours. |
| `PORT` | The port you open Langosta on. Without it, 8080. |
| `LISTEN_ON` | `127.0.0.1` lets only this computer open Langosta. Without it, every device on your network can. |
| `SITE_NAME` | The name at the top of the page. |
| `ALLOWED_HOSTS` | Names you open Langosta by, separated by commas, such as `reddit.example.org`. Addresses, `localhost`, and names under `.local`, `.lan`, `.home`, `.internal` or `.ts.net` always work. |
| `REDLIB_URL` | Your own Redlib, if you [run one already](#if-you-already-run-redlib). |
| `KOKORO_URL` | A [Kokoro](https://github.com/remsky/Kokoro-FastAPI) server that reads articles aloud. |
| `USE_REMOVEPAYWALL` | `on` asks removepaywall.co for an article its site refuses. It sends that article's address to them. |

Want articles read out loud? Put these two lines in `.env` and run `docker compose up -d`. The voice is a
1.5 GB download and takes about 2 GB of memory.

    COMPOSE_PROFILES=voice
    KOKORO_URL=http://kokoro:8880

If a site won't give up an article, Langosta also checks the Wayback Machine for a copy.

## Keeping a post

The bookmark at the top of a post keeps it. With a mouse and a wide window there's one next to the ✕ on the list too.
Click it again to let the post go.

What you keep is a copy on your own computer: the post, its comments, the article and the post's own pictures. Until the
post is two days old it keeps up with the new comments, then it stays as it is. If Reddit removes the post, your copy stays. Videos aren't copied, so
those play only as long as they're online.

Your kept posts are behind the bookmark next to the cog, which shows up with the first one. They live in the `data` volume, not
in the settings backup.

## In a feed reader

Langosta makes an RSS feed of your list, so its posts show up in FreshRSS, Miniflux or whatever you use. The address is on the
Settings page, under "Your list": `/feed.xml` for the whole list, or one topic.

- Subscribe with the same address you open Langosta with, like `http://192.168.1.20:8080/feed.xml`. With `localhost` the links
  work only on that computer.
- The feed reader has to reach Langosta. One on your own computer, server or phone can, on the same network. One that runs on
  the web only can if you have [your own domain](#your-own-domain-with-a-password), and if it lets you put in the name and
  password.
- FreshRSS and Miniflux block feeds from your own network until you allow them. FreshRSS needs
  `INTERNAL_HOST_ALLOWLIST: "192.168.1.20:8080"`, Miniflux needs `FETCHER_ALLOW_PRIVATE_NETWORKS: "1"`.

## When Reddit asks for a login

You don't need a Reddit account. But every now and then Reddit stops showing posts to people who aren't logged in. When
that happens Langosta tells you, and you can give it the login of a Reddit account to keep going. Use a spare one, not
your main one: Reddit might ban it, and redlib turns on "I am over eighteen" in it.

1. Log in to reddit.com with the spare account.
2. Open the browser's developer tools (F12), then Application (Storage in Firefox), then Cookies.
3. Copy the value of `reddit_session` and paste it in Settings.
4. Close the tab, but don't log out.

The login is good for about six months, and Settings shows when it runs out.

## When no posts come in

If the page says your network has no address for www.reddit.com, or that Redlib can't reach Reddit, something at home
probably blocks Reddit: Pi-hole, AdGuard Home, NextDNS, parental controls in the router, or your provider. Allow
`reddit.com`, `redd.it`, `redditmedia.com` and `redditstatic.com` there and run `docker compose restart`. Or let only
Langosta and its Redlib ask another DNS server. For that, make a file named `compose.override.yaml` next to
`compose.yaml`:

    services:
      langosta:
        dns: [1.1.1.1, 9.9.9.9]
      redlib:
        dns: [1.1.1.1, 9.9.9.9]

and run `docker compose up -d`. If you already have that file, add the `dns` lines to it. Reddit stays blocked for everything
else on your network.

## If you already run Redlib

Langosta brings its own, and that's the easy way. To use yours, it has to be the
[Nachtalb fork](https://github.com/Nachtalb/redlib), 2026.1210.1 or newer. Put its address in `.env`, and give Langosta
another port, because yours probably has 8080 already:

    REDLIB_URL=http://192.168.1.20:8080
    PORT=8090

Use the address of the computer, not `localhost`, which means something else inside Docker. Then start only Langosta, with
`docker compose up -d langosta`, and use that line again when you update. If Reddit asks for a login, give it to your
Redlib, not to Langosta's Settings.

## Behind a reverse proxy

No proxy yet? [These steps](#your-own-domain-with-a-password) set one up. If you have one, point it at port 8080 and put the name you use in `ALLOWED_HOSTS`. The proxy has to pass the `Host` header on. Caddy and
Traefik do that already, nginx needs `proxy_set_header Host $host;`. Give it a name of its own, like
`reddit.example.org`. A path like `example.org/reddit` doesn't work. If people can reach it from the internet, put a login
in front of it, because Langosta doesn't have one, and make sure nobody gets around it by port 8080. If the proxy runs on the
same computer and not in Docker, `LISTEN_ON=127.0.0.1` in `.env` does that.

## Keys

On a post, if you like the keyboard:

| Key | What it does |
|---|---|
| `n` and `p` | Next and previous answer |
| `x` | Fold this answer and go to the next one |
| `k` | Keep this post, or let it go |
| `s` | Side by side, or stacked |
| `[` and `]` | More room for the article, or for the comments |
| `l` | Read the article out loud, if you added the voice |

## What it connects to

Nothing in it reports back to me. It does need the internet to show you things:

- Redlib asks Reddit for posts, comments and pictures. If Redlib doesn't start, Langosta looks up www.reddit.com in your
  DNS, to tell you if that's why.
- Langosta gets the articles from their sites, and from the Wayback Machine if a site says no.
- Your browser loads the pictures of articles from the sites they're on, on the list too, so those sites can see your
  address, like when you visit them. Videos from other sites, like YouTube, load from there when you play them,
  and so does an article's own page when you click "Read it here".
- If you open a Reddit share link, Langosta asks Reddit where it leads.
