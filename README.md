<h1 align="center"><img src="langosta/static/img/icon.svg" width="64" alt=""><br>Langosta</h1>
<p align="center"><b>Read Reddit like a morning paper.</b><br>
<a href="https://langosta.online/demo/">Try the demo</a> · <a href="https://langosta.online">Website</a> · <a href="#install">Install</a> · <a href="https://langosta.online/#coffee">Buy me a coffee</a></p>

<picture>
  <source srcset="https://langosta.online/shots/list-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/list.png" alt="The list: two top stories, then a section for each topic">
</picture>

I was spending too much time on Reddit. I still wanted the good stuff, but there was always one more post. A newspaper
has a last page, so I made a Reddit reader that has one too. Langosta picks the posts that stand out in the subs you
follow and puts them on one list. You read it, and then you're done.

The [demo](https://langosta.online/demo/) shows the whole app with made-up posts. For something real, read
[The HN Paper](https://langosta.online/hn/): Langosta makes it from Hacker News every morning, and you can read it on the web.

- **The list ends.** Every topic has a few spots. If nothing good happened today, a spot stays empty.
- **Comments, not upvotes.** A post gets in when people talk about it more than its own sub usually does, so a small sub
  can beat a huge one.
- **One story, every sub's comments.** When five subs are talking about the same thing, you get one page with all their
  comments, each sub in its own color, next to the article.
- **It's yours.** It runs on your own machine, and you pick the topics, the subs and how picky it is. No account, no ads,
  no tracking.

<picture>
  <source srcset="https://langosta.online/shots/post-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/post.png" alt="A post: the article on the left, the comments of five subs on the right">
</picture>

## Install

You need [Docker](https://docs.docker.com/get-started/get-docker/) and a computer that's on when you want to read,
best at home. It takes about 100 MB of memory. Open a terminal and run:

    mkdir langosta
    cd langosta
    curl -O https://raw.githubusercontent.com/Juan-de-Costa-Rica/langosta/main/compose.yaml
    docker compose up -d

(On Windows, use PowerShell and write `curl.exe` instead of `curl`. On Linux, if Docker says "permission denied", put
`sudo` in front of `docker`.)

Open <http://localhost:8080> and give it about a minute to make the first list. It starts with some subs to get you going.
Put in your own on the Settings page, the cog at the top right.

**Good to know:**

- There's no password, so keep it on your own network. It only reads: nobody can post or vote with it.
- Port 8080 already taken? Put `PORT=8090`, or whatever is free, in a file named `.env` next to `compose.yaml`.
- Now and then Reddit wants a login to show posts. Then Langosta tells you, and you can
  [give it one](docs/guide.md#when-reddit-asks-for-a-login).
- I run it on Linux. I haven't tried Windows, a Mac or a Raspberry Pi yet, so if you do,
  [tell me how it went](https://github.com/Juan-de-Costa-Rica/langosta/issues).

**To update**, run the `curl` line again, then `docker compose pull` and `docker compose up -d`. Your settings and what
you've read stay.

## More

- [Everyday use](docs/guide.md): your phone, another port, all the settings, reading out loud, a reverse proxy, a Redlib
  you already run, and what Langosta connects to
- [On a VPS](docs/vps.md), like a DigitalOcean droplet: how to install it there, keep it closed and open it from your phone
- [How it works](docs/how-it-works.md), if you want to look at the code or run your own version

## Support

Something broken, or an idea? [Open an issue](https://github.com/Juan-de-Costa-Rica/langosta/issues). I make
this on my own, it's free and there are no ads in it. If you like that it ends, you can
[buy me a coffee](https://langosta.online/#coffee).

## License

Free for personal and any other noncommercial use, under the [PolyForm Strict License 1.0.0](LICENSE.md).
[NOTICE.md](NOTICE.md) lists the parts other people made.

Langosta has nothing to do with Reddit the company.
