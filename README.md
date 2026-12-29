<h1 align="center"><img src="langosta/static/img/icon.svg" width="64" alt=""><br>Langosta</h1>
<p align="center"><b>Reddit posts it five times. Read it once.</b></p>
<p align="center">Langosta is a Reddit reader. When your subs post the same story, you get one page with all their comments.
The rest is one list, and it ends.</p>
<p align="center"><a href="https://langosta.online/demo/posts/bridge1/">Try the demo</a> · <a href="https://langosta.online">Website</a> · <a href="#install">Install</a> · <a href="https://langosta.online/#coffee">Buy me a coffee</a></p>

<picture>
  <source srcset="https://langosta.online/shots/list-dark.png" media="(prefers-color-scheme: dark)">
  <img src="https://langosta.online/shots/list.png" alt="The list: two top stories, then a section for each topic">
</picture>

I was spending too much time on Reddit, and there was always one more post. So I made a reader that has a last one.

Try the [demo](https://langosta.online/demo/posts/bridge1/), with made-up posts, or read [The HN Paper](https://langosta.online/hn/), made
from Hacker News every morning.

- **One story, every sub's comments.** Five subs post the same news, you get one page with their comments and the
  article. Read it once, and the other posts about it are gone from your list too.
- **The list ends.** Every topic has a few spots. If nothing good happened today, a spot stays empty.
- **Comments, not upvotes.** A post ranks by its comments against what its sub usually gets, so a small sub can beat a huge
  one.
- **Keep a post.** You get a copy with its comments, and it stays when Reddit removes the post.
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

- **On your phone**, on the same network, open `http://` + your computer's address + `:8080`. The guide says
  [how to find it](docs/guide.md#on-your-phone-and-other-devices), and how to read [away from home](docs/guide.md#away-from-home).
- There's no password, so keep it on your own network. It only reads: nobody can post or vote with it.
- Port 8080 already taken? Put `PORT=8090`, or whatever is free, in a file named `.env` next to `compose.yaml`.
- No posts after a few minutes? The page says why. Often it's an ad blocker like Pi-hole that also
  [blocks Reddit](docs/guide.md#when-no-posts-come-in).
- Now and then Reddit wants a login to show posts. Then Langosta tells you, and you can
  [give it one](docs/guide.md#when-reddit-asks-for-a-login).
- I run it on Linux. I haven't tried Windows, a Mac or a Raspberry Pi yet, so if you do,
  [tell me how it went](https://github.com/Juan-de-Costa-Rica/langosta/issues).

**To update**, run the `curl` line again, then `docker compose pull` and `docker compose up -d`. Your settings and what
you've read stay.

## More

- [Everyday use](docs/guide.md): your phone, away from home, all the settings, an RSS feed, reading out loud, your own domain, a
  Redlib you already run, and what Langosta connects to
- [On a VPS](docs/vps.md), like a DigitalOcean droplet: how to install it there, keep it closed and open it from your phone
- [How it works](docs/how-it-works.md), if you want to look at the code or run your own version

## Support

Something broken, or an idea? [Open an issue](https://github.com/Juan-de-Costa-Rica/langosta/issues). I make
this on my own. If you like it, you can [buy me a coffee](https://langosta.online/#coffee).

## License

Langosta is open source, under the [GNU AGPL v3](LICENSE). Use it, change it, share it. If you pass on a changed version, or let
other people use one over a network, share your changes under the same license.

[NOTICE.md](NOTICE.md) lists the parts other people made.

Langosta has nothing to do with Reddit the company.
