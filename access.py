"""Operator-only Discord login and target selection."""
import getpass
import sys

import discord
from blueprint import SERVER_NAME


def setup_permissions():
    return discord.Permissions(manage_channels=True, manage_roles=True,
                               view_channel=True, send_messages=True,
                               read_message_history=True)


def read_token():
    if not sys.stdin.isatty():
        raise RuntimeError("Open a local interactive terminal for the hidden token prompt.")
    return getpass.getpass("Startup Lab setup bot token (input hidden): ").strip()


async def target(client, guild_id=None):
    while True:
        matches = [g async for g in client.fetch_guilds(limit=None)
                   if g.name == SERVER_NAME and (guild_id is None or g.id == guild_id)]
        if len(matches) == 1:
            print("Confirmed bot membership in Startup Lab.", flush=True)
            return matches[0].id
        if len(matches) > 1:
            guild_id = int(input("Multiple servers match. Enter the intended Server ID: "))
            continue
        print(f"This bot cannot see the requested {SERVER_NAME} server.")
        url = discord.utils.oauth_url(client.user.id, permissions=setup_permissions(),
                guild=discord.Object(id=guild_id) if guild_id else discord.utils.MISSING,
                scopes=("bot",))
        print("Open this URL as the server owner or a member with Manage Server.")
        print(url)
        print(f"Select {SERVER_NAME}, authorize, and place the bot role above the studio roles.")
        if input("Press Enter to recheck, or type q to quit: ").strip().lower() == "q":
            raise RuntimeError("Authorization pending.")


async def login_and_run(operation, guild_id=None, status=None, token_reader=read_token):
    while True:
        async with discord.Client(intents=discord.Intents.none(),
                                  allowed_mentions=discord.AllowedMentions.none(),
                                  max_ratelimit_timeout=None) as client:
            if status:
                status("Waiting for private input.")
            token = token_reader()
            if status:
                status("Checking bot identity with Discord.")
            try:
                await client.login(token)
            except discord.LoginFailure:
                print("Discord rejected that token. Copy the current token from the app's Bot page, then retry.", flush=True)
                continue
            finally:
                del token
            if status:
                status("Checking server membership.")
            selected = await target(client, guild_id)
            if status:
                status("Bot membership confirmed.")
            await operation(client, selected)
            return
