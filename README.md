# Garage Hack

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/Granite-City-Workspaces/garage-hack?quickstart=1)

A pretend Garage you can program. You get your own Home Assistant with the Garage's music player, TVs, board and robot vacuum, all simulated. Nothing here is connected to the real room, so break whatever you like.

## Start in your browser (easiest)
1. Click the **Open in GitHub Codespaces** button above, then **Create new codespace**. You need a free GitHub account. The first start takes about seven minutes. Later starts are quick.
2. When it asks if you trust the authors, click **Trust Folder & Continue**. If the page says "Opening Remote" for more than ten minutes, refresh it.
3. Wait for "Your sandbox is ready" in the terminal. It shows a link, a username and a password.
4. Ctrl+click the link (Cmd+click on a Mac). Sign in, then click **Garage** in the left menu.
5. Back in the terminal, run `python examples/mood.py demo`. The room in your browser changes. Try `focus` and `social` too.

Stop the codespace when you're done, at [github.com/codespaces](https://github.com/codespaces). Your GitHub account includes some free hours each month, and a running codespace uses them.

## Start on your own computer
You need [Docker Desktop](https://www.docker.com/products/docker-desktop/), running, and [git](https://git-scm.com/downloads). Open a terminal (PowerShell on Windows):

```
git clone https://github.com/Granite-City-Workspaces/garage-hack.git
cd garage-hack
docker compose up -d --build
docker compose exec workspace python scripts/bootstrap.py
```

Then open http://localhost:8123 and sign in. Run anything else the same way: `docker compose exec workspace python examples/mood.py demo`. When you're done, `docker compose stop`. To carry on later, `docker compose up -d`.

VS Code users with the **Dev Containers** extension can choose **Reopen in Container** instead, and everything starts by itself.

## What's in the room

| Name in code | What it is |
|---|---|
| `media_player.garage` | Music. Play, pause, skip, volume |
| `media_player.garage_cave` | Cave TV |
| `media_player.garage_lobby` | Lobby TV |
| `light.garage_vibe` | The board |
| `sensor.garage_now_playing` | Song, artist and album |
| `vacuum.garage` | Robot vacuum. `robots/` has an API to map and drive it |

There is also a pretend [Reachy Mini](projects/reachy/README.md), a small expressive robot. See him at http://localhost:8791.

The real room uses, or plans to use, the same names, so good work can move there later. Limits and quirks: [docs/entities.md](docs/entities.md).

## Make something
- **By clicking:** in Home Assistant, go to Settings, then Automations. What you save lands in `ha/config/automations.yaml`. To share it, see [CONTRIBUTING.md](CONTRIBUTING.md).
- **With Python:** copy a file in `examples/`. Your token is already set up.
- **With anything else:** use Home Assistant's [REST](https://developers.home-assistant.io/docs/api/rest) or [WebSocket](https://developers.home-assistant.io/docs/api/websocket) API. The address and token are in `.env`.
- **With robots:** see [robots/README.md](robots/README.md), or give the pretend [Reachy Mini](projects/reachy/README.md) something to do.

Need a first project? See [docs/ideas.md](docs/ideas.md). Stuck? See [docs/help.md](docs/help.md). Ready to share? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Rules
1. **Sandbox only.** The sandbox is blocked from reaching anything on your local network. Leave that block in place. Don't connect it to real devices, in the building or anywhere else you don't own, and don't scan networks. To try something on the real room, ask Granite City staff for a test session.
2. **Keep keys private.** Never commit `.env`, and never set a port to Public in Codespaces.
3. **Nothing goes live by itself.** Staff review and install anything that reaches the real room.

Shared under the [MIT license](LICENSE).
