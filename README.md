<h1 align="center"><img src="langosta/static/img/icon.svg" width="64" alt=""><br>Langosta</h1>
<p align="center"><b>Read Reddit like a morning paper.</b><br>
<a href="https://langosta.online/demo/">Try the demo</a> · <a href="https://langosta.online">Website</a> · <a href="#install">Install</a></p>

<picture>
  <source srcset="https://langosta.online/shots/list-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/list.png" alt="The list: two top stories, then a section for each topic">
</picture>

A feed never ends. Langosta gives you one list of the posts that stand out in the subs you follow, and
then you are done. It runs on your own machine, with no account, no ads and no tracking.

- **A list that ends.** Each topic has a few places, and a post has to beat what its own sub usually gets.
  A small sub can win over a loud one. A place stays empty when nothing stands out.
- **The article and the comments, side by side.** No tabs. Or stacked, if you like that better.
- **The same news once.** When several subs talk about one story, their comments share one page.
- **Articles read aloud**, if you add the optional voice. It runs on your machine too.
- **Yours.** Topics, subs, hidden words and how picky the list is. Everything stays on your machine.

<picture>
  <source srcset="https://langosta.online/shots/post-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/post.png" alt="A post: the article on the left, the comments of three subs on the right">
</picture>

## Install

Langosta runs in [Docker](https://docs.docker.com/get-started/get-docker/), on any computer that is on when you
want to read: a home server, or the one you are using now. It needs about 100 MB of memory, and a home internet
connection, because Reddit blocks most data centers.

1. Get the files and start. In a terminal (PowerShell on Windows), with Docker running:

       git clone https://github.com/Juan-de-Costa-Rica/langosta
       cd langosta
       docker compose up -d

2. Open <http://localhost:8080>. The first list takes about a minute.
3. Click Settings and make the topics and subs your own.

If Docker says that port 8080 is in use, put `PORT=8090` (or any free one) in a file named `.env` beside
`compose.yaml` and start again. Then use that number wherever this page says 8080.

### On your phone and other devices

Any device on your home network can open Langosta: go to `http://` + the address of the computer it runs on +
`:8080`, for example `http://192.168.1.20:8080`.

To find that address, look on the computer it runs on:

- Windows: run `ipconfig` and read "IPv4 Address".
- Mac: System Settings, Wi-Fi, then Details next to your network.
- Linux: run `hostname -I` and take the first one.

If a phone finds nothing there, check that it is on the same network, and that the computer is awake and its
firewall lets port 8080 in.

There is no password. Whoever can reach that address can read your list and change its settings, but nobody can
post or vote through it. To keep it to the computer it runs on, put `LISTEN_ON=127.0.0.1` in `.env` and run
`docker compose up -d`.

### Day to day

Langosta runs in the background and fetches new posts by itself. It starts again whenever Docker does. With Docker
Desktop, turn on "Start Docker Desktop when you sign in to your computer" in its settings.

Run these in the `langosta` folder:

| To | Run |
|---|---|
| Update | `git pull`, then `docker compose up -d --build` |
| Stop it, and keep your data | `docker compose down` |
| Start it again, or use a changed `.env` | `docker compose up -d` |
| See what it is doing | `docker compose logs -f` |
| Remove it and all its data | `docker compose down --volumes --rmi all`, then delete the folder |

### Behind a reverse proxy

Point the proxy at port 8080, let it pass the `Host` header on (Caddy and Traefik do; nginx needs
`proxy_set_header Host $host;`), and put your name for Langosta in `ALLOWED_HOSTS`. If the internet can reach that
name, have the proxy ask for a login: Langosta has none.

### When Reddit asks for a login

You do not need a Reddit account. Now and then Reddit stops showing posts to people who are not logged in.
Langosta then tells you, and works again once you give it the login of a Reddit account. Use a spare
account, never your main one: Reddit may ban it, and redlib turns on "I am over eighteen" in it.

Log in to reddit.com with the spare account, open the browser's developer tools, then Application
(Firefox: Storage), then Cookies. Copy the value of `reddit_session` and paste it under Settings.
Close the tab without logging out. A session lasts about six months; Settings shows when it ends.

## Settings

Topics, subs, hidden words and the shape of the list are on the Settings page, with a backup of all of it.
The rest is set in a file named `.env` beside `compose.yaml`, one `NAME=value` a line:

| Variable | What it does |
|---|---|
| `TZ` | Your time zone, for example `Europe/Madrid`. |
| `PORT` | The port you open Langosta on. Without it, 8080. |
| `LISTEN_ON` | `127.0.0.1` lets only this computer open Langosta. Without it, every device on your network can. |
| `SITE_NAME` | The name at the top of the page. |
| `ALLOWED_HOSTS` | Names you open Langosta by, separated by commas, such as `reddit.example.org`. Addresses, `localhost`, and names under `.local`, `.lan`, `.home`, `.internal` or `.ts.net` always work. |
| `KOKORO_URL` | A [Kokoro](https://github.com/remsky/Kokoro-FastAPI) server that reads articles aloud. |
| `USE_REMOVEPAYWALL` | `on` asks removepaywall.co for an article its site refuses. It sends that article's address to them. |

To have articles read aloud, put these two lines in `.env` and run `docker compose up -d`. The voice needs about 2 GB of
memory.

    COMPOSE_PROFILES=voice
    KOKORO_URL=http://kokoro:8880

When a site refuses an article, Langosta also looks for a copy in the Wayback Machine.

## How it works

Langosta is plain Python with no packages to install, and browser code with no build step.
[Redlib](https://github.com/Nachtalb/redlib) (2026.1210.1 or newer) talks to Reddit; Langosta reads Redlib's pages.
Clips play with [hls.js](https://github.com/video-dev/hls.js).

| Module | Job |
|---|---|
| `redlib.py`, `parse.py`, `reddit_session.py` | Read Reddit through redlib |
| `ranking.py`, `stories.py`, `feed.py` | Choose the list |
| `articles.py`, `reader_view.py`, `speech.py` | Read linked articles |
| `refresher.py` | Fetch new posts and save copies in the background |
| `store.py`, `settings.py` | What is remembered |
| `app.py`, `server.py`, `pages.py` | Serve the pages |

Try it without Reddit, on made-up posts:

    python -m tests.fake_redlib 8081 &
    REDLIB_URL=http://127.0.0.1:8081 DATA_DIR=/tmp/langosta python -m langosta

The website is in `website/`: `python -m website.build OUT` writes it, with a demo made by the app itself.

Run the tests with `python -m unittest`. The browser checks need Chromium: `python -m tests.browser`.

## Support

Found a bug, or miss something? [Open an issue](https://github.com/Juan-de-Costa-Rica/langosta/issues).

## License

Free for personal and other noncommercial use, under the [PolyForm Strict License 1.0.0](LICENSE.md).
[NOTICE.md](NOTICE.md) lists the parts by others.

Langosta is not connected to Reddit.
