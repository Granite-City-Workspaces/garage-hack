# Sharing your work

1. Fork this repo and commit your change to your fork. In a codespace, GitHub offers to make the fork when you first commit.
2. Open a pull request. Say what it does and how you tried it.
3. The checks run by themselves: they start the whole sandbox and test it. A maintainer then reviews and merges.

Put your project in its own folder, `projects/<your-project>/`, with a short README. **Sharing an automation you made by clicking?** Move it out of `ha/config/automations.yaml` into its own file, `ha/config/packages/<your_project>.yaml`, under a line that says `automation:`. That way two people's work never collides. `garage.yaml` in the same folder has an example at the bottom.

Change the shared setup (`ha/`, `docker/`, `compose.yaml`, `scripts/`) only when your project needs it, and say why.

To run the checks yourself, in the workspace (on your own computer, `docker compose exec workspace bash` gets you there):

```
python scripts/check_safe.py
python -m pytest -q tests
cd robots && python -m pytest -q
```

Found a security problem? Tell Granite City staff privately instead of opening an issue.

This repo is public and uses the [MIT license](LICENSE). What you contribute is shared under it, so leave out anything you want to keep to yourself.
