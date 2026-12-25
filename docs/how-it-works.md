# How it works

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
