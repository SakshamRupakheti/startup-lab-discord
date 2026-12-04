# Setup and access

## Discord application

Create a bot under an application in the [Discord Developer Portal](https://discord.com/developers/applications). Copy its **Bot token** from the **Bot** page. If you reset it, any earlier value stops working. The application ID, client secret and authorization URL are different values. Enter only the bot token in the local prompt.

The application must allow Guild Install. The installer prints an authorization URL with the bot scope and these permissions: Manage Channels, Manage Roles, View Channels, Send Messages and Read Message History. Authorize the bot into the server whose name matches `SERVER_NAME` in `blueprint.py`. Use `--guild-id` when more than one server has that name. The bot role must sit above any studio role it needs to change.

Use `python studio.py plan --paste-box` to inspect the live server without changing it. `apply` provisions it and verifies the result. `audit` checks the live result later. The masked paste box is available on systems with Tk. A normal terminal uses a hidden prompt.

## Access model

Unassigned users, Guests, Mentors and members with only a functional role can read welcome and the manifesto. Core Builders can participate on the studio floor. Studio Lead and Co-Founder can also enter leadership and all project workspaces. A project role grants only its matching project workspace. Functional roles describe skills and do not open confidential rooms by themselves.

The installer removes invitation, mass-mention and administrative privileges from the ordinary roles it manages. Channel overwrites restrict every managed room. Discord server owners and members with Administrator bypass those restrictions. Review outside roles and individual permission overrides before relying on the access map.

The bot verifies effective role permissions and exact channel overwrites. Human identity and invitation reviews remain owner tasks under **Server Settings → Members** and **Server Settings → Invites**.

## Recovery

An interrupted run can be repeated. Discord rate limits are handled by discord.py, including waits longer than a minute. Each successful operation is logged in `.local/<server-id>/operations.log`. The latest audit lives beside it. If a run stops, inspect the last `STOP` record, resolve the listed blocker, then run `plan` and `apply` again.

The installer hides unused default Text channels and Voice channels categories without deleting their content. A bot can lose access to a category once its default access is denied. The installer leaves such a category alone after the restriction is in place, and the final live audit checks whether it remains visible to unassigned users. A server owner can review or remove old starter rooms in Discord.
