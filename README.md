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
- **Articles read aloud**, by a voice that runs on your machine too.
- **Yours.** Topics, subs, hidden words and how picky the list is. Everything stays in one folder.

<picture>
  <source srcset="https://langosta.online/shots/post-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/post.png" alt="A post: the article on the left, the comments of three subs on the right">
</picture>

## Install

You need Docker and a home internet connection: Reddit blocks most data centers.

1. Get the files and start:

       git clone https://github.com/Juan-de-Costa-Rica/langosta && cd langosta
       docker compose up -d

2. Open <http://localhost:8080>. The first list takes about a minute.
3. Click Settings and make the topics and subs your own.

To update, run `git pull && docker compose up -d --build`. To stop, run `docker compose down`; your
data stays.

### On your phone and other devices

Any device on your home network can open Langosta: go to `http://` + the address of the computer it runs on +
`:8080`, for example `http://192.168.1.20:8080`.

To find that address, look on the computer it runs on:

- Windows: run `ipconfig` and read "IPv4 Address".
- Mac: System Settings, Wi-Fi, then Details next to your network.
- Linux: run `hostname -I` and take the first one.

There is no password. Whoever can reach that address can read your list and change its settings, but nobody can
post or vote through it. To keep it to the computer it runs on, put `LISTEN_ON=127.0.0.1` in a file named `.env`
beside `compose.yaml` and run `docker compose up -d`.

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
| `LISTEN_ON` | `127.0.0.1` lets only this computer open Langosta. Without it, every device on your network can. |
| `SITE_NAME` | The name at the top of the page. |
| `REDDIT_SESSION_FILE` | Where the Reddit session is kept for redlib. The compose file sets it. |
| `ALLOWED_HOSTS` | Names you open Langosta by, separated by commas, such as `reddit.example.org`. Addresses, `localhost`, and names under `.local`, `.lan`, `.home`, `.internal` or `.ts.net` always work. |
| `KOKORO_URL` | A [Kokoro](https://github.com/remsky/Kokoro-FastAPI) server that reads articles aloud. |
| `USE_REMOVEPAYWALL` | `on` asks removepaywall.co for an article its site refuses. It sends that article's address to them. |

To have articles read aloud, put `KOKORO_URL=http://kokoro:8880` in `.env` and start with
`docker compose --profile voice up -d`. The voice needs about 2 GB of memory.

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
