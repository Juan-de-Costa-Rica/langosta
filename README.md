<h1 align="center"><img src="langosta/static/img/icon.svg" width="64" alt=""><br>Langosta</h1>
<p align="center"><b>Read Reddit like a morning paper.</b><br>
<a href="https://langosta.online/demo/">Try the demo</a> · <a href="https://langosta.online">Website</a> · <a href="#install">Install</a> · <a href="https://langosta.online/#coffee">Buy me a coffee</a></p>

<picture>
  <source srcset="https://langosta.online/shots/list-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/list.png" alt="The list: two top stories, then a section for each topic">
</picture>

I built this because I was spending too much time on Reddit. I still wanted the good stuff, but there was always one
more post. A newspaper has a last page, so I made a Reddit reader that has one too. Langosta looks at the subs you
follow, picks the posts that stand out, and puts them on one list, plus a few from Reddit's Popular page (set that to
zero if you don't want them). You read it, and then you're done.

It runs on your own machine. No account, no ads, no tracking.

- **The list ends.** Each topic gets a few spots, and a post has to do better than what its sub usually gets. So a small
  sub can beat a huge one, and if nothing good happened today a spot just stays empty. Read it all and still want
  something? One button brings three more.
- **One story, every sub's comments.** When five subs are talking about the same thing, you get one page with the
  comments from all of them, each sub in its own color. Turn subs on and off, switch between the articles they linked to,
  and pick if it looks in your subs only, or anywhere on Reddit that posted the same link.
- **Article and comments side by side.** No more jumping between tabs. You can stack them if you like that better.
- **Nothing plays by itself.** Videos and GIFs wait until you click them.
- **It can read articles out loud**, in English and Spanish, if you add the voice. That runs on your machine too.
- **You pick everything.** Topics, subs, words you never want to see in a title, how picky it is, and what happens to a
  post after you read it.

<picture>
  <source srcset="https://langosta.online/shots/post-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/post.png" alt="A post: the article on the left, the comments of five subs on the right">
</picture>

## Install

You need Docker and a computer that's on when you want to read: your home server, a Raspberry Pi with a 64-bit system, or
just the one you're using now. It only takes about 100 MB of memory. Run it at home, because Reddit blocks most data
centers and a VPS probably won't work.

**Never used Docker?** It runs apps like this one in their own little box. Get
[Docker Desktop](https://docs.docker.com/get-started/get-docker/) for Windows or a Mac, or
[Docker Engine](https://docs.docker.com/engine/install/) for Linux. Start it and wait until it says it's running.

1. Open a terminal and run these four lines:

       mkdir langosta
       cd langosta
       curl -O https://raw.githubusercontent.com/Juan-de-Costa-Rica/langosta/main/compose.yaml
       docker compose up -d

   On Windows, use PowerShell and these ones:

       mkdir langosta
       cd langosta
       curl.exe -O https://raw.githubusercontent.com/Juan-de-Costa-Rica/langosta/main/compose.yaml
       docker compose up -d

2. Open <http://localhost:8080>. Give it about a minute to make the first list.
3. It starts with some subs to get you going. Go to Settings (the cog at the top right) and put in your own.

On Linux, if Docker says "permission denied", put `sudo` in front of the `docker` commands.

Port 8080 already taken? Put `PORT=8090` (or whatever is free) in a file named `.env` next to `compose.yaml` and start it
again. Then use that number wherever I say 8080. On Windows, make that file with `Add-Content .env "PORT=8090"`, because
Notepad likes to call it `.env.txt` and then it doesn't work.

I run it on Linux. I haven't tried it on Windows, a Mac or a Raspberry Pi yet, so if you do,
[tell me how it went](https://github.com/Juan-de-Costa-Rica/langosta/issues).

### On your phone and other devices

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

### Day to day

It runs in the background, gets new posts by itself, and comes back whenever Docker does. On Docker Desktop, turn on
"Start Docker Desktop when you sign in to your computer" in the settings.

Run these in the `langosta` folder:

| To | Run |
|---|---|
| Update | the `curl` line again, then `docker compose pull`, then `docker compose up -d`. It replaces `compose.yaml`, so keep your own changes in `.env` |
| Stop it, and keep your data | `docker compose down` |
| Start it again, or use a changed `.env` | `docker compose up -d` |
| See what it is doing | `docker compose logs -f` |
| Remove it and all its data | `docker compose down --volumes --rmi all`, then delete the folder |

### Keys

On a post, if you like the keyboard:

| Key | What it does |
|---|---|
| `n` and `p` | Next and previous answer |
| `x` | Fold this answer and go to the next one |
| `s` | Side by side, or stacked |
| `[` and `]` | More room for the article, or for the comments |
| `l` | Read the article out loud, if you added the voice |

### If you already run Redlib

Langosta brings its own, and that's the easy way. To use yours, it has to be the
[Nachtalb fork](https://github.com/Nachtalb/redlib), 2026.1210.1 or newer. Put its address in `.env`, and give Langosta
another port, because yours probably has 8080 already:

    REDLIB_URL=http://192.168.1.20:8080
    PORT=8090

Use the address of the computer, not `localhost`, which means something else inside Docker. Then start only Langosta, with
`docker compose up -d langosta`, and use that line again when you update. If Reddit asks for a login, give it to your
Redlib, not to Langosta's Settings.

### Behind a reverse proxy

Point it at port 8080 and put the name you use in `ALLOWED_HOSTS`. The proxy has to pass the `Host` header on. Caddy and
Traefik do that already, nginx needs `proxy_set_header Host $host;`. Give it a name of its own, like
`reddit.example.org`. A path like `example.org/reddit` doesn't work. If people can reach it from the internet, put a login
in front of it, because Langosta doesn't have one.

### When Reddit asks for a login

You don't need a Reddit account. But every now and then Reddit stops showing posts to people who aren't logged in. When
that happens Langosta tells you, and you can give it the login of a Reddit account to keep going. Use a spare one, not
your main one: Reddit might ban it, and redlib turns on "I am over eighteen" in it.

1. Log in to reddit.com with the spare account.
2. Open the browser's developer tools (F12), then Application (Storage in Firefox), then Cookies.
3. Copy the value of `reddit_session` and paste it in Settings.
4. Close the tab, but don't log out.

The login is good for about six months, and Settings shows when it runs out.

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

## What it connects to

Nothing in it reports back to me. It does need the internet to show you things:

- Redlib asks Reddit for posts, comments and pictures.
- Langosta gets the articles from their sites, and from the Wayback Machine if a site says no.
- Your browser loads the pictures of articles from the sites they're on, on the list too, so those sites can see your
  address, like when you visit them. Videos from other sites, like YouTube, load from there when you play them.
- If you open a Reddit share link, Langosta asks Reddit where it leads.

## How it works

It's plain Python with no packages to install, and the browser side has no build step.
[Redlib](https://github.com/Nachtalb/redlib) (2026.1210.1 or newer) does the talking to Reddit and
Langosta reads its pages, so big thanks to the people who make it. Videos play with
[hls.js](https://github.com/video-dev/hls.js).

| Module | Job |
|---|---|
| `redlib.py`, `parse.py`, `reddit_session.py` | Read Reddit through redlib |
| `ranking.py`, `stories.py`, `feed.py` | Choose the list |
| `articles.py`, `reader_view.py`, `speech.py` | Read linked articles |
| `refresher.py` | Fetch new posts and save copies in the background |
| `store.py`, `settings.py` | What is remembered |
| `app.py`, `server.py`, `pages.py` | Serve the pages |

To run your own version of the code, clone it and run `docker build -t ghcr.io/juan-de-costa-rica/langosta .` before
`docker compose up -d`.

If you want to play with the code without hitting Reddit, there are made-up posts:

    python -m tests.fake_redlib 8081 &
    REDLIB_URL=http://127.0.0.1:8081 DATA_DIR=/tmp/langosta python -m langosta

The website is in `website/`. `python -m website.build OUT` builds it, and the demo is the real app on made-up posts.

Run the tests with `python -m unittest`. The browser checks need Chromium: `python -m tests.browser`.

## Support

Something broken, or an idea? [Open an issue](https://github.com/Juan-de-Costa-Rica/langosta/issues). I make
this on my own, it's free and there are no ads in it. If you like that it ends, you can
[buy me a coffee](https://langosta.online/#coffee).

## License

Free for personal and any other noncommercial use, under the [PolyForm Strict License 1.0.0](LICENSE.md).
[NOTICE.md](NOTICE.md) lists the parts other people made.

Langosta has nothing to do with Reddit the company.
