"""One-shot, REST-only Startup Lab provisioning with a fresh, independent audit."""
import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import discord

from access import login_and_run, setup_permissions
from blueprint import (BASE, BUILDERS, COLORS, DOCUMENTS, FORUMS, LEADERSHIP, LEADS,
                       PROJECT_CHANNELS, PROJECT_PREFIX, PUBLIC_READ, READ_ONLY, SERVER_NAME,
                       VOICE, document, project_label)

LOCAL = Path(__file__).resolve().parent / ".local"
REASON = "Startup Lab studio provisioning"
P = discord.Permissions
O = discord.PermissionOverwrite
# With View Channel off, these ordinary abilities take effect only inside an
# explicitly visible workspace. A small allowlist also drops future admin flags.
BASIC = P(send_messages=True, read_message_history=True, connect=True, speak=True,
          use_voice_activation=True, send_messages_in_threads=True)
OPTIONAL = P(add_reactions=True, attach_files=True, embed_links=True, stream=True,
             use_external_emojis=True, change_nickname=True)
SENSITIVE = P(administrator=True, manage_roles=True, manage_channels=True,
              manage_guild=True, manage_webhooks=True, create_instant_invite=True,
              mention_everyone=True, kick_members=True, ban_members=True,
              manage_messages=True, manage_threads=True, moderate_members=True,
              mute_members=True, deafen_members=True, move_members=True, manage_nicknames=True,
              manage_expressions=True, manage_events=True, view_audit_log=True)


def clock():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@contextmanager
def exclusive(directory):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / "run.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if sys.platform == "win32":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise RuntimeError("Another installer is running for this server on this machine.") from exc
        yield


def perms(p):
    return ", ".join(name for name, enabled in p if enabled) or "none"


def unique(items, label):
    items = list(items)
    if len(items) > 1:
        raise RuntimeError(f"Ambiguous {label}. Resolve the duplicate names before rerunning.")
    return next(iter(items), None)


def acl(cat, name, guild, roles, bot_role):
    project = cat.startswith(PROJECT_PREFIX)
    allowed = (*LEADS, cat) if project else LEADS if cat == LEADERSHIP else BUILDERS
    rule = {guild.default_role: O(view_channel=name in PUBLIC_READ), bot_role: O(view_channel=True, send_messages=True, read_message_history=True)}
    if name in READ_ONLY:
        rule[guild.default_role].send_messages = False
        rule[guild.default_role].send_messages_in_threads = False
    for label in allowed:
        if label in roles:
            rule[roles[label]] = O(view_channel=True)
            if name in READ_ONLY and label in LEADS:
                rule[roles[label]].send_messages = True
    return rule


def signature(mapping):
    return {(target.id, isinstance(target, discord.Role) or getattr(target, "type", None) is discord.Role):
            tuple(p.value for p in overwrite.pair()) for target, overwrite in mapping.items()}


def kind(ch):
    return ch.type.name


class Run:
    def __init__(self, client, guild_id, directory, project):
        self.client = client
        self.guild_id = guild_id
        self.directory = directory
        self.project = project
        self.actions = []
        self.issues = []
        self.project_file = directory / "projects.json"
        self.tracked = set(json.loads(self.project_file.read_text(encoding="utf-8"))) if self.project_file.exists() else set()

    def owns(self, label):
        return not label.startswith(PROJECT_PREFIX) or label == self.project or label in self.tracked

    def register_project(self):
        if self.project and self.project not in self.tracked:
            role = self.roles.get(self.project)
            cat = self.cats.get(self.project)
            if bool(role) != bool(cat):
                raise RuntimeError("Project name collides with an existing orphan role or category. Review its membership and choose a distinct name.")
            self.tracked.add(self.project)
            tmp = self.project_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(sorted(self.tracked)), encoding="utf-8")
            tmp.replace(self.project_file)

    async def refresh(self):
        self.g = await self.client.fetch_guild(self.guild_id, with_counts=False)
        if self.g.name != SERVER_NAME:
            raise RuntimeError("Server identity changed. Stopped.")
        self.channels = list(await self.g.fetch_channels())
        self.me = await self.g.fetch_member(self.client.user.id)
        self.bot_role = unique((r for r in self.me.roles if r.tags and r.tags.bot_id == self.me.id),
                               "installation role")
        if not self.bot_role:
            raise RuntimeError("Cannot identify this bot's installation role.")
        self.roles = {}
        self.cats = {}
        self.rooms = {}
        self.structure = dict(BASE)
        project_keys = self.tracked | {r.name for r in self.g.roles if r.name.startswith(PROJECT_PREFIX)}
        project_keys.update(c.name for c in self.channels if kind(c) == "category" and c.name.startswith(PROJECT_PREFIX))
        if self.project:
            project_keys.add(self.project)
        if len({k.casefold() for k in project_keys}) != len(project_keys):
            raise RuntimeError("Project names differ only by case. Use the exact existing project name.")
        for key in sorted(project_keys):
            self.structure[key] = PROJECT_CHANNELS
        self.colors = dict(COLORS, **{key: 0x557F83 for key in project_keys})
        for label in self.colors:
            role = unique((r for r in self.g.roles if r.name.casefold() == label.casefold()), f"role {label}")
            if role:
                self.roles[label] = role
        for cat in self.structure:
            parent = unique((c for c in self.channels if kind(c) == "category" and c.name.casefold() == cat.casefold()), cat)
            if parent:
                self.cats[cat] = parent
            for name in self.structure[cat]:
                children = [c for c in self.channels if parent and c.category_id == parent.id and c.name == name]
                if not children and cat in BASE:
                    # Preserve existing discussions and their audience. Only the stock
                    # general room can be adopted automatically from outside the layout.
                    reserved = {c.id for c in self.channels if kind(c) == "category" and
                                (c.name.casefold() in {s.casefold() for s in self.structure} or c.name.startswith(PROJECT_PREFIX))}
                    children = [c for c in self.channels if c.category_id not in reserved and
                                kind(c) != "category" and c.name == name]
                    for candidate in children:
                        origin = next((c for c in self.channels if c.id == candidate.category_id), None)
                        if (name != "general" or kind(candidate) != "text" or candidate.overwrites or
                                (origin and (origin.name.casefold() != "text channels" or origin.overwrites))):
                            raise RuntimeError(f"Existing {name} is outside its intended category. Move it after reviewing its audience, or rename it to keep it separate.")
                room = unique(children, f"{cat} / {name}")
                if room:
                    allowed = {"voice"} if name in VOICE else {"text", "forum"} if name in FORUMS else {"text", "news"} if name == "announcements" else {"text"}
                    if kind(room) not in allowed:
                        raise RuntimeError(f"Existing {cat} / {name} has incompatible type {kind(room)}.")
                    self.rooms[cat, name] = room

    def record(self, line):
        print(line, flush=True)
        with (self.directory / "operations.log").open("a", encoding="utf-8") as stream:
            stream.write(clock() + " " + line + "\n")

    async def change(self, label, action):
        self.actions.append(label)
        if self.write:
            try:
                result = await action()
            except discord.HTTPException as exc:
                self.record(f"STOP {label} (HTTP {exc.status}, Discord {exc.code})")
                raise
            self.record("DONE " + label)
            return result
        print("PENDING " + label, flush=True)

    def inspect_external(self):
        self.issues = []
        if "DISCOVERABLE" in self.g.features:
            self.issues.append("Disable Server Discovery to keep the studio invitation-only.")
        known = {r.id for r in self.roles.values()} | {self.g.id, self.bot_role.id}
        for role in self.g.roles:
            if role.id not in known and role.permissions.value & SENSITIVE.value:
                self.issues.append(f"Review unrelated role {role.name} with {perms(P(role.permissions.value & SENSITIVE.value))}.")
        managed = {x.id for x in (*self.rooms.values(), *self.cats.values())}
        for channel in self.channels:
            if channel.id in managed:
                continue
            for target, rule in channel.overwrites.items():
                if target.id == self.bot_role.id:
                    continue
                if rule.pair()[0].value & (SENSITIVE.value | P(view_channel=True).value):
                    self.issues.append(f"Review explicit access on unmanaged {channel.name} for target {target.id}.")
            for label, role in self.roles.items():
                if label not in BUILDERS and channel.permissions_for(role).view_channel:
                    self.issues.append(f"Unmanaged {channel.name} is visible to {label}.")
                    break
            if channel.permissions_for(self.g.default_role).view_channel:
                self.issues.append(f"Unmanaged {channel.name} is visible to unassigned members.")
            for role in self.g.roles:
                if role.id not in known and role.permissions.view_channel and channel.permissions_for(role).view_channel:
                    self.issues.append(f"Review legacy visibility on {channel.name} via {role.name}.")

    def capability_checks(self):
        errors = []
        desired = setup_permissions()
        if self.me.guild_permissions.administrator:
            errors.append("Remove Administrator from the bot before running setup.")
        # The bot must retain its management and publishing rights after @everyone is tightened.
        persistent = self.baseline().value
        for role in self.me.roles:
            if not role.is_default() and role not in self.roles.values():
                persistent |= role.permissions.value
        missing = (desired.value & ~persistent) | (self.baseline().value & ~self.me.guild_permissions.value)
        if missing:
            errors.append(f"Grant the setup bot these missing permissions: {perms(P(missing))}.")
        for label, role in self.roles.items():
            if role.managed or role >= self.me.top_role:
                errors.append(f"Move the bot above the editable {label} role or resolve the name collision.")
        known = {r.id for r in self.roles.values()} | {self.g.id, self.bot_role.id}
        if any(r.id not in known and r.permissions.value & SENSITIVE.value for r in self.g.roles):
            errors.append("Review the unrelated privileged roles listed in the audit before applying studio access.")
        if "DISCOVERABLE" in self.g.features:
            errors.append("Disable Server Discovery before provisioning the private studio.")
        return errors

    def baseline(self):
        return P(BASIC.value | (self.g.default_role.permissions.value & OPTIONAL.value))

    async def role_changes(self):
        base = self.baseline()
        if self.g.default_role.permissions != base:
            await self.change("Restrict @everyone to ordinary workspace abilities",
                lambda: self.g.default_role.edit(permissions=base, reason=REASON))
        for label, color in self.colors.items():
            if self.write and not self.owns(label):
                continue
            role = self.roles.get(label)
            options = dict(name=label, colour=discord.Colour(color), permissions=P.none(),
                           mentionable=False, hoist=False, reason=REASON)
            if not role:
                await self.change(f"Create role {label}", lambda: self.g.create_role(**options))
            elif (role.name != label or role.colour.value != color or role.permissions.value or role.mentionable or role.hoist):
                await self.change(f"Reconcile role {label}", lambda: role.edit(**options))

    async def hierarchy(self):
        existing = [self.roles[k] for k in COLORS if k in self.roles]
        if existing != sorted(existing, reverse=True):
            # Reuse the studio roles' existing slots. Other roles keep their relative order.
            slots = sorted((r.position for r in existing), reverse=True)
            if len(set(slots)) != len(slots):
                slots = list(range(len(existing), 0, -1))
            await self.change("Order studio roles", lambda: self.g.edit_role_positions(
                positions=dict(zip(existing, slots)), reason=REASON))

    async def channel_changes(self):
        for cat, names in self.structure.items():
            if self.write and not self.owns(cat):
                continue
            parent = self.cats.get(cat)
            rules = acl(cat, None, self.g, self.roles, self.bot_role)
            if not parent:
                parent = await self.change(f"Create private category {cat}",
                    lambda: self.g.create_category(cat, overwrites=rules, reason=REASON))
            elif parent.name != cat or signature(parent.overwrites) != signature(rules):
                await self.change(f"Reconcile category {cat}",
                    lambda: parent.edit(name=cat, overwrites=rules, reason=REASON))
            for name in names:
                room = self.rooms.get((cat, name))
                rules = acl(cat, name, self.g, self.roles, self.bot_role)
                if not room:
                    kwargs = dict(category=parent, overwrites=rules, reason=REASON)
                    create = self.g.create_text_channel
                    if name in VOICE:
                        create = self.g.create_voice_channel
                    elif name in FORUMS and "COMMUNITY" in self.g.features:
                        create = self.g.create_forum
                        topic, tags = FORUMS[name]
                        kwargs.update(topic=topic, available_tags=[discord.ForumTag(name=t) for t in tags])
                    await self.change(f"Create {cat} / {name}", lambda: create(name, **kwargs))
                elif not parent or room.category_id != parent.id or signature(room.overwrites) != signature(rules):
                    await self.change(f"Reconcile parent and access for {cat} / {name}",
                        lambda: room.edit(category=parent, overwrites=rules, reason=REASON))

    async def legacy_changes(self):
        managed = {x.id for x in (*self.rooms.values(), *self.cats.values())}
        for channel in self.channels:
            if channel.id in managed or channel.name not in {"Text channels", "Voice channels", "General"}:
                continue
            parent = next((item for item in self.channels if item.id == channel.category_id), None)
            if parent and parent.name in {"Text channels", "Voice channels"} and parent.overwrites_for(self.g.default_role).view_channel is False:
                continue
            rules = dict(channel.overwrites)
            current = channel.overwrites_for(self.g.default_role)
            if current.view_channel is not False:
                bot = channel.overwrites_for(self.bot_role)
                current.view_channel = False
                bot.view_channel = True
                bot.send_messages = True
                bot.read_message_history = True
                rules[self.g.default_role] = current
                rules[self.bot_role] = bot
                await self.change(f"Close unused starter channel {channel.name}",
                    lambda: channel.edit(overwrites=rules, reason=REASON))

    async def order(self, label, objects):
        if objects != sorted(objects, key=lambda c: (c.position, c.id)):
            # Pin to a release-tested discord.py REST route. High-level move() requires a Gateway cache.
            start = min(c.position for c in objects)
            positions = [dict(id=c.id, position=start+i) for i, c in enumerate(objects)]
            await self.change(f"Order {label}", lambda: self.client.http.bulk_channel_update(
                self.g.id, positions, reason=REASON))

    async def ordering(self):
        await self.order("studio categories", [self.cats[k] for k in BASE if k in self.cats])
        for cat, names in self.structure.items():
            if self.write and not self.owns(cat):
                continue
            await self.order(cat, [self.rooms[cat, n] for n in names if (cat, n) in self.rooms])

    def boundaries(self):
        for (cat, name), room in self.rooms.items():
            public = name in PUBLIC_READ
            principals = {"@everyone": self.g.default_role, **self.roles}
            for label, role in principals.items():
                project = cat.startswith(PROJECT_PREFIX)
                visible = public or label in LEADS or (label == cat if project else cat != LEADERSHIP and label == "Core Builder")
                got = room.permissions_for(role)
                if got.view_channel != visible:
                    self.issues.append(f"Visibility mismatch: {cat} / {name} for {label}.")
                if visible and (not got.read_message_history or got.send_messages != (name not in READ_ONLY or label in LEADS)):
                    self.issues.append(f"Read/write mismatch: {cat} / {name} for {label}.")
                if name in VOICE and visible and not (got.connect and got.speak):
                    self.issues.append(f"Voice access mismatch: {cat} / {name} for {label}.")
                if got.view_channel and got.value & SENSITIVE.value:
                    self.issues.append(f"Unexpected privileged access: {cat} / {name} for {label}.")
            # Exact ACL comparison in channel_changes additionally catches every
            # per-member exception and unrelated role grant, including mixed-role leaks.

    async def publications(self):
        grouped = {}
        for room, key, title, body in DOCUMENTS:
            grouped.setdefault(room, {})[key] = document(key, title, body)
        for name, contents in grouped.items():
            cat = next(cat for cat in BASE if name in BASE[cat])
            room = self.rooms.get((cat, name))
            found = {}
            if room:
                effective = room.permissions_for(self.me)
                if not (effective.view_channel and effective.read_message_history):
                    self.issues.append(f"Cannot verify message history in {name}.")
                    continue
                async for msg in room.history(limit=None):
                    if msg.author.id != self.me.id:
                        continue
                    key = msg.content.rsplit("\n-# Startup Lab · ", 1)
                    if len(key) == 2 and key[1] in contents:
                        if key[1] in found:
                            self.issues.append(f"Duplicate bot publication {key[1]} in {name}.")
                        found[key[1]] = msg
            for key, content in contents.items():
                msg = found.get(key)
                if msg is None:
                    await self.change(f"Publish {key} in {name}",
                        lambda: room.send(content, allowed_mentions=discord.AllowedMentions.none()))
                elif msg.content != content:
                    await self.change(f"Update bot publication {key} in {name}",
                        lambda: msg.edit(content=content, allowed_mentions=discord.AllowedMentions.none()))

    async def inspect(self, messages=True):
        self.write = False
        self.actions = []
        await self.refresh()
        self.inspect_external()
        await self.role_changes()
        await self.hierarchy()
        await self.channel_changes()
        await self.legacy_changes()
        await self.ordering()
        self.boundaries()
        self.checked_messages = messages
        if messages:
            await self.publications()

    def report(self, label):
        extras = self.bot_role.permissions.value & ~setup_permissions().value
        projects = sum(k.startswith(PROJECT_PREFIX) for k in self.cats)
        lines = [f"# {label}", "", clock(), "",
                 f"Observed {len(self.cats)} matching categories, {len(self.rooms)} matching rooms, "
                 f"{len(self.roles)} matching studio/project roles and {projects} project categories.",
                 "Read fresh role and channel records from Discord. " +
                 ("Checked bot-authored publication history where readable." if self.checked_messages else "Publication history was outside this structural check."),
                 "Checks cover canonical channel types and order, relative studio role order, exact role/member "
                 "overwrites, and per-role visibility, posting and voice access.",
                 f"Installation role permissions: {perms(self.bot_role.permissions)}.",
                 f"Installation role permissions beyond the requested setup mask: {perms(P(extras))}.",
                 f"Bot effective permissions across guild roles: {perms(self.me.guild_permissions)}.",
                 "The server owner and any Administrator bypass channel restrictions. "
                 "Human identity assignments and outstanding invitation links require owner review.",
                 "Project isolation: " + ("checked across the listed project roles and rooms." if projects else "no live project to test."),
                 "", f"Pending changes: {len(self.actions)}. Findings: {len(self.issues)}.",
                 *["- " + s for s in self.actions + self.issues]]
        report = self.directory / "latest-audit.md"
        tmp = report.with_suffix(".tmp")
        tmp.write_text("\n\n".join(lines) + "\n", encoding="utf-8")
        tmp.replace(report)
        print("Audit saved to", report, flush=True)


async def execute(client, guild_id, mode, project):
    directory = LOCAL / str(guild_id)
    with exclusive(directory):
        run = Run(client, guild_id, directory, project)
        run.record(f"START {mode}")
        await run.inspect()
        capabilities = run.capability_checks()
        run.issues.extend(capabilities)
        run.report("Preflight" if mode == "apply" else "Live " + mode)
        if mode != "apply":
            if mode == "audit" and (run.actions or run.issues):
                raise RuntimeError("Audit has outstanding findings. See latest-audit.md.")
            return
        if capabilities:
            raise RuntimeError("\n".join(capabilities))
        run.register_project()
        # Fix the guild baseline first. Re-evaluate legacy rooms after that change.
        # Avoid publicizing any material until the complete permission audit passes.
        run.write = True
        await run.role_changes()
        await run.refresh()
        await run.hierarchy()
        await run.channel_changes()
        await run.refresh()
        await run.legacy_changes()
        await run.refresh()
        await run.ordering()
        await run.inspect(messages=False)
        if run.issues or run.actions:
            run.report("Structural verification — publication withheld")
            raise RuntimeError("Structural verification requires attention. See latest-audit.md.")
        await run.publications()  # read-only check for ambiguous prior publications
        if run.issues:
            run.report("Publication preflight")
            raise RuntimeError("Publication history requires attention. See latest-audit.md.")
        run.write = True
        await run.publications()
        await run.inspect()
        run.report("Final live audit")
        if run.actions or run.issues:
            raise RuntimeError("Final live audit has outstanding findings.")
        run.record("PASS — fresh live audit; no pending changes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("plan", "apply", "audit"))
    parser.add_argument("--guild-id", type=int, help="Pin a specific Startup Lab server ID")
    parser.add_argument("--project", metavar="STARTUP", help="Include a private workspace for a real startup")
    parser.add_argument("--paste-box", action="store_true", help="Open a masked local token dialog")
    args = parser.parse_args()
    project = project_label(args.project) if args.project is not None else None
    async def operation(client, guild_id):
        await execute(client, guild_id, args.mode, project)
    if args.paste_box:
        from token_dialog import read_from_dialog
        asyncio.run(login_and_run(operation, args.guild_id, token_reader=read_from_dialog))
    else:
        asyncio.run(login_and_run(operation, args.guild_id))


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, ValueError) as exc:
        sys.exit(str(exc))
    except discord.LoginFailure:
        sys.exit("Discord rejected the bot token. Recheck your application and rerun.")
    except discord.HTTPException as exc:
        sys.exit(f"Discord stopped the run (HTTP {exc.status}, code {exc.code}). Review permissions and rerun plan.")
    except (discord.RateLimited, OSError, asyncio.TimeoutError) as exc:
        sys.exit(f"Run paused ({type(exc).__name__}). Check connectivity or retry after the cooldown.")
