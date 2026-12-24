# Security

Found a way out of the sandbox, a leaked key, or anything about a real building in this repo? Please don't open an issue. Use **Report a vulnerability** on this repo's [Security tab](https://github.com/Granite-City-Workspaces/garage-hack/security), which only the maintainers can see.

**What the sandbox promises**
- Nothing in it connects to a real device, and its code can't reach your local network (`docker/net.sh`).
- Home Assistant and the Robot API need a login, are reachable only from your own computer or your own codespace, and use keys made on your machine.

**What it doesn't promise**
- Code in the sandbox can use the internet. Read other people's projects before you run them, like any code.
- Setting a Codespaces port to Public puts your sandbox on the internet, with only its password in the way.
