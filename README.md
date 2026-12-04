# Startup Lab Discord template

A free, one-shot Discord server installer for a private startup studio. It provisions a complete example blueprint with eight categories, 32 rooms, nine studio roles and eleven operating messages. It can also add isolated project workspaces on demand. The bot exits after setup and needs no hosting.

The installer uses the official Discord bot API through [discord.py](https://discordpy.readthedocs.io/). It reads the server before changing it, reports a plan, resumes interrupted runs and verifies the final permissions. It never needs a personal-account self-bot.

## Quick start

Start with a new Discord server you own. Name it **Startup Lab**, or set `SERVER_NAME` in `blueprint.py` to its exact name. Applying the template replaces the server-wide `@everyone` permissions and reconciles access on matching roles and rooms. On an existing server, review `plan` before applying changes.

1. Install Python 3.10 or newer. Download or clone this repository.
2. Create a Discord application in the [Developer Portal](https://discord.com/developers/applications). Open **Bot** and copy or reset its token. Keep the token private.
3. Run `start.cmd` on Windows or the commands below on macOS and Linux. The token goes into a hidden local prompt or masked local paste box.
4. If the bot has not joined the server, open the authorization URL printed by the program, choose **Startup Lab**, approve, then press Enter in the terminal to recheck.
5. Run `plan`, review it, then run `apply`. A successful run ends with `PASS — fresh live audit; no pending changes`.

```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python studio.py plan
python studio.py apply
python studio.py audit
```

On Windows, double-click `start.cmd` to run `apply` with a masked paste box. The same launcher accepts commands such as `start.cmd plan` and `start.cmd audit`.

The bot needs **Manage Channels**, **Manage Roles**, **View Channels**, **Send Messages** and **Read Message History**. The generated invitation requests those five permissions. Place its role above any existing roles it must edit. Administrator and privileged Gateway intents are unnecessary. See [setup and permissions](docs/SETUP.md).

## Create a private project

Use an approved real startup name. Each project gets a dedicated access role, category, seven text rooms and a voice room.

```bash
python studio.py plan --project "Actual Startup Name"
python studio.py apply --project "Actual Startup Name"
```

Assign the resulting project role only to approved collaborators. The installer checks access boundaries across project roles. No sample project is created automatically.

## Adapt the blueprint

Edit [`blueprint.py`](blueprint.py). Set `SERVER_NAME`, then change the category map, role colors, forum definitions and operating messages. The source file is the complete, inspectable template. Run `plan` before applying it to a server that already has content. Keep category and room names unique, since the installer uses them to identify existing resources.

The code recognizes existing resources by name and category, preserves messages and reconciles access. Ambiguous names and incompatible channel types stop the run for human review. It does not delete resources. The read-only `audit` command returns a nonzero exit status if changes or findings remain.

## Local state and safety

Operations and audits are stored in `.local/<server-id>/`. Preserve that directory between runs and keep it private. The bot token is requested interactively and is not saved by the program. `.gitignore` excludes local state and environment files. Review existing invites and human role assignments in Discord, since the requested bot permissions do not enumerate them.

After a passing audit, the server owner may remove the setup bot through **Server Settings → Members → setup bot → Kick**. The roles, rooms and messages remain. Reauthorize the bot temporarily when adding a project later.

The first live deployment and its failure recovery are described in [what we learned](docs/ITERATIONS.md). Run the local simulation with `python tests/verify.py` after installing dependencies.

MIT licensed. Contributions are welcome through issues and pull requests.
