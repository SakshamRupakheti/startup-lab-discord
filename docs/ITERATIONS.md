# Lessons from the first live build

The example blueprint was built on a server that started with Discord's default rooms. The following steps informed the reusable installer.

1. **Use a bot token from the correct application.** The OAuth invitation link identifies the bot and grants server access. It does not authenticate API requests. A reset bot token invalidates the old one. The local masked paste box helps avoid accidentally copying a screenshot or link instead of the token.
2. **Check the target server before writing.** Authorization can succeed against the wrong server. The installer looks for the configured server name, and `--guild-id` resolves duplicate names. A rename or fresh server authorization can be picked up on the next membership check.
3. **Expect a rate limit.** The first live pass hit a Discord rate limit after creating its first role. discord.py now waits through the limit. Rerunning after an interruption reuses already-created resources.
4. **Keep the bot's access while closing starter rooms.** Denying `@everyone` visibility on old categories can prevent the bot from editing their children. The installer grants its installation role view access during the first restriction and skips an already-hidden starter child. The server owner can review old content separately.
5. **Verify what Discord actually contains.** The final live audit checks categories, rooms, roles, ordering, overwrites, effective access and bot-authored messages. A clean result has zero pending changes and findings. The first production run reached that state after the recovery steps above.

The local simulation covers preview, an interrupted write, repeat application, a permissions leak and two independent project spaces. It cannot replace the audit of the intended live server.
