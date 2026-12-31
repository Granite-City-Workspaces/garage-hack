# Help

Run `docker compose` commands on your own computer, in the project folder. **In Codespaces** there is no `docker` command. Press Ctrl+Shift+P (Cmd+Shift+P on a Mac) and choose **Codespaces: Rebuild Container** instead. That restarts everything and keeps your files.

**Something did not start.** Run `docker compose ps`, then `docker compose logs homeassistant --tail 50`. The usual causes are Docker Desktop not running, or low memory (give Docker at least 4 GB).

**"Port is already allocated".** Something else uses port 8123, 8790 or 8791. In VS Code, make a file named `.env` in the project folder with the line `HA_PORT=8124`, `ROBOT_API_PORT=8795` or `REACHY_PORT=8796`, then run `docker compose up -d` again.

**I lost my password.** It's in `.env`, in the project folder.

**I want to start over.** On your computer, run `bash scripts/reset.sh` (on Windows, use Git Bash). In Codespaces, delete the codespace and create a new one. Your own files are kept; only the login, keys and Home Assistant's saved state are cleared. Commit your work before you delete a codespace.

**Home Assistant says my YAML is wrong.** Go to Developer tools, then YAML, then Check configuration. To load a change, restart from the same page, or run `docker compose restart homeassistant`.

**The robot refuses to go anywhere.** It accepts points only inside its allowed area (x and y from 1000 to 2000). After manual driving, run `docker compose restart robot-sim`.

**Reachy is not answering.** Run `docker compose logs reachy-sim --tail 30`, then `docker compose restart reachy-sim`.

**My code can't reach something on my own network.** That's on purpose: sandbox code can use the internet, but not the speakers, TVs, printers or other computers near you (see `docker/net.sh`).

**"dependency failed to start: container garage-hack-net-1 is unhealthy".** The sandbox couldn't block your local network, so it stopped. Update Docker Desktop and try again. If it still fails, use Codespaces and open an issue.

**The Home Assistant phone app won't connect.** Expected. Use a browser.
