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

## Another port

Port 8080 already taken? Put `PORT=8090` (or whatever is free) in a file named `.env` next to `compose.yaml` and start it
again. Then use that number wherever I say 8080. On Windows, make that file with `Add-Content .env "PORT=8090"`, because
Notepad likes to call it `.env.txt` and then it doesn't work.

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

## When Reddit asks for a login

You don't need a Reddit account. But every now and then Reddit stops showing posts to people who aren't logged in. When
that happens Langosta tells you, and you can give it the login of a Reddit account to keep going. Use a spare one, not
your main one: Reddit might ban it, and redlib turns on "I am over eighteen" in it.

1. Log in to reddit.com with the spare account.
2. Open the browser's developer tools (F12), then Application (Storage in Firefox), then Cookies.
3. Copy the value of `reddit_session` and paste it in Settings.
4. Close the tab, but don't log out.

The login is good for about six months, and Settings shows when it runs out.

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

Point it at port 8080 and put the name you use in `ALLOWED_HOSTS`. The proxy has to pass the `Host` header on. Caddy and
Traefik do that already, nginx needs `proxy_set_header Host $host;`. Give it a name of its own, like
`reddit.example.org`. A path like `example.org/reddit` doesn't work. If people can reach it from the internet, put a login
in front of it, because Langosta doesn't have one.

## Keys

On a post, if you like the keyboard:

| Key | What it does |
|---|---|
| `n` and `p` | Next and previous answer |
| `x` | Fold this answer and go to the next one |
| `s` | Side by side, or stacked |
| `[` and `]` | More room for the article, or for the comments |
| `l` | Read the article out loud, if you added the voice |

## What it connects to

Nothing in it reports back to me. It does need the internet to show you things:

- Redlib asks Reddit for posts, comments and pictures.
- Langosta gets the articles from their sites, and from the Wayback Machine if a site says no.
- Your browser loads the pictures of articles from the sites they're on, on the list too, so those sites can see your
  address, like when you visit them. Videos from other sites, like YouTube, load from there when you play them,
  and so does an article's own page when you click "Read it here".
- If you open a Reddit share link, Langosta asks Reddit where it leads.
