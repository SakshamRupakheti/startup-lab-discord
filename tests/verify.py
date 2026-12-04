"""Exercise the real discord.py models and installer against an in-memory REST transport."""
import asyncio
import copy
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import discord
import studio
from blueprint import BASE, COLORS, DOCUMENTS, project_label

GID, UID, BOT_ROLE = 111000, 222000, 333000
USER = dict(id=str(UID), username="setup", discriminator="0", avatar=None, bot=True)


class Server:
    def __init__(self, community):
        self.community = community
        self.seq = 400000
        self.roles = {GID: dict(id=GID, name="@everyone", position=0, permissions=discord.Permissions.general().value | studio.BASIC.value),
                      BOT_ROLE: dict(id=BOT_ROLE, name="Setup Bot", position=1, managed=True,
                                     tags={"bot_id": UID}, permissions=studio.setup_permissions().value)}
        self.channels = {}
        self.messages = {}
        self.writes = 0

    def new_id(self):
        self.seq += 1
        return self.seq

    async def get_guild(self, guild_id, **kwargs):
        assert guild_id == GID
        return dict(id=GID, name="Startup Lab", owner_id=1000, roles=list(self.roles.values()),
                    features=["COMMUNITY"] if self.community else [])

    async def get_all_guild_channels(self, guild_id):
        return list(self.channels.values())

    async def get_member(self, guild_id, user_id):
        return dict(user=USER, roles=[BOT_ROLE], flags=0, joined_at=None)

    async def edit_role(self, guild_id, role_id, **fields):
        self.writes += 1
        self.roles[role_id].update(fields)
        return self.roles[role_id]

    async def create_role(self, guild_id, **fields):
        self.writes += 1
        rid = self.new_id()
        for r in self.roles.values():
            if r["position"] > 0:
                r["position"] += 1
        self.roles[rid] = dict(id=rid, position=1, **fields)
        return self.roles[rid]

    async def move_role_position(self, guild_id, positions, **kwargs):
        self.writes += 1
        for p in positions:
            self.roles[p["id"]]["position"] = p["position"]
        return list(self.roles.values())

    async def create_channel(self, guild_id, channel_type, **fields):
        self.writes += 1
        cid = self.new_id()
        self.channels[cid] = dict(id=cid, type=channel_type, guild_id=GID, position=len(self.channels), bitrate=64000, user_limit=0,
                                  **fields)
        for tag in self.channels[cid].get("available_tags", []):
            tag.setdefault("id", self.new_id())
        return self.channels[cid]

    async def edit_channel(self, channel_id, **fields):
        self.writes += 1
        self.channels[channel_id].update(fields)
        return self.channels[channel_id]

    async def bulk_channel_update(self, guild_id, data, **kwargs):
        self.writes += 1
        for p in data:
            self.channels[p["id"]]["position"] = p["position"]

    async def logs_from(self, channel_id, limit, before=None, after=None, around=None):
        return [m for m in reversed(self.messages.get(channel_id, [])) if not before or m["id"] < before][:limit]

    async def send_message(self, channel_id, *, params):
        self.writes += 1
        msg = dict(id=self.new_id(), type=0, channel_id=channel_id, author=USER,
                   content=params.payload["content"], attachments=[], embeds=[], mentions=[],
                   mention_roles=[], edited_timestamp=None, pinned=False)
        self.messages.setdefault(channel_id, []).append(msg)
        return msg


async def scenario(root, community):
    studio.LOCAL = root
    server = Server(community)
    client = discord.Client(intents=discord.Intents.none())
    client.http = client._connection.http = server
    client._connection.user = discord.ClientUser(state=client._connection, data=USER)
    async def run(mode, project=None):
        await studio.execute(client, GID, mode, project)

    # Existing starter channel with a real user's message must be reused.
    general = await server.create_channel(GID, 0, name="general")
    existing = dict(id=1, channel_id=general["id"], type=0, author={**USER, "id":"12345"},
                    content="Original message", attachments=[], embeds=[], mentions=[], mention_roles=[])
    server.messages[general["id"]] = [existing]
    before = server.writes
    await run("plan")
    assert server.writes == before
    # Lose the network after a successful Discord create but before client receives the response.
    real_create = server.create_channel
    async def interrupt(gid, typ, **kwargs):
        result = await real_create(gid, typ, **kwargs)
        if kwargs.get("name") == "weekly-goals":
            raise OSError("simulated connection loss")
        return result
    server.create_channel = interrupt
    try:
        await run("apply")
    except OSError:
        pass
    else:
        raise AssertionError("interrupted run did not stop")
    server.create_channel = real_create
    await run("apply")
    assert len(server.channels) == 40 and len(server.roles) == 11
    assert len([c for c in server.channels.values() if c["type"] == 15]) == 2 * community
    assert sum(map(len, server.messages.values())) == 12 and existing in server.messages[general["id"]]
    before = server.writes
    await run("apply")
    await run("audit")
    assert server.writes == before
    # Live order can drift independently of resource existence.
    def swap_position(a, b):
        a["position"], b["position"] = b["position"], a["position"]
    channels_by_name = {c["name"]: c for c in server.channels.values()}
    roles_by_name = {r["name"]: r for r in server.roles.values()}
    swap_position(channels_by_name["engineering"], channels_by_name["code-review"])
    swap_position(channels_by_name["01 — HEADQUARTERS"], channels_by_name["06 — SHIP ROOM"])
    swap_position(roles_by_name["Guest"], roles_by_name["Studio Lead"])
    await run("apply")
    assert channels_by_name["engineering"]["position"] < channels_by_name["code-review"]["position"]
    assert channels_by_name["01 — HEADQUARTERS"]["position"] < channels_by_name["06 — SHIP ROOM"]["position"]
    assert roles_by_name["Guest"]["position"] < roles_by_name["Studio Lead"]["position"]
    for label in ("Offline A", "Offline B"):
        await run("apply", project_label(label))
    assert len(server.channels) == 58 and len(server.roles) == 13
    by_name = {r["name"]: r["id"] for r in server.roles.values()}
    cats = {c["name"]: c["id"] for c in server.channels.values() if c["type"] == 4}
    ids = {c["id"]: c for c in server.channels.values()}
    g = await client.fetch_guild(GID)
    rooms = await g.fetch_channels()
    def member(*roles):
        return discord.Member(guild=g, state=client._connection, data={
            "user":{**USER, "id":"99000"}, "roles":[by_name[k] for k in roles], "flags":0, "joined_at":None})
    for room in rooms:
        if room.category_id in {cats["Project · Offline A"], cats["Project · Offline B"]}:
            owner = ids[room.category_id]["name"]
            other = "Project · Offline A" if owner.endswith("B") else "Project · Offline B"
            assert room.permissions_for(member("Guest", owner)).view_channel
            assert not room.permissions_for(member("Core Builder", "Engineer", other)).view_channel
        if room.name == "studio-finances":
            assert not room.permissions_for(member("Guest", "Engineer", "Mentor")).view_channel
            assert room.permissions_for(member("Co-Founder")).view_channel
    before = server.writes
    await run("apply", project_label("Offline A"))
    assert server.writes == before
    # Inject a per-member leak: audit fails without writing, apply closes it.
    leak = next(c for c in server.channels.values() if c["name"] == "studio-finances")
    leak["permission_overwrites"] = list(leak["permission_overwrites"]) + [
        dict(id=99000, type=1, allow="1024", deny="0")]
    try:
        await run("audit")
    except RuntimeError:
        pass
    else:
        raise AssertionError("member overwrite leak missed")
    await run("apply")
    assert all(int(x["id"]) != 99000 for x in leak["permission_overwrites"])
    # An orphan project role must not cause creation of a new project workspace.
    await server.create_role(GID, name="Project · Unregistered", permissions=0)
    try:
        await run("apply")
    except RuntimeError:
        pass
    else:
        raise AssertionError("orphan should be reported")
    assert not any(c["name"] == "Project · Unregistered" for c in server.channels.values())
    # A duplicate must abort before any new write.
    await server.create_channel(GID, 0, name="welcome", parent_id=cats["01 — HEADQUARTERS"])
    before = server.writes
    try:
        await run("apply")
    except RuntimeError as exc:
        assert "Ambiguous" in str(exc)
    else:
        raise AssertionError("duplicate accepted")
    assert server.writes == before


async def main():
    assert sum(map(len, BASE.values())) == 32 and len(COLORS) == 9 and len(DOCUMENTS) == 11
    for community in (False, True):
        with tempfile.TemporaryDirectory() as temp:
            await scenario(Path(temp), community)
    print("PASS: standard and Community setups, resume, duplicate prevention, repeat runs, preserved history, two-project isolation, role combinations and member-overwrite repair")


asyncio.run(main())
