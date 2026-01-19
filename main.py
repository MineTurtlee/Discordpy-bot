import pylxd
import discord
from discord import ui
from discord.ext.commands import AutoShardedBot
import json
import logging
import os
from ansi.color import fg
import traceback
import sys
from discord import errors
from typing import Optional
import importlib
from discord.utils import _is_submodule

class Logs(logging.Logger):
    def __init__(self, name: str, level=logging.INFO):
        super().__init__(name, level)

        handler = logging.StreamHandler()
        handler.setFormatter(ColorFormatter(
            '[%(asctime)s] %(levelname)s <%(name)s>: %(message)s'
        ))

        self.addHandler(handler)
        self.propagate = False

class ColorFormatter(logging.Formatter):
    COLORS = {
        logging.DEBUG: fg.default,
        logging.INFO: fg.brightblue,
        logging.WARNING: fg.yellow,
        logging.ERROR: fg.red,
        logging.CRITICAL: fg.red,
    }

    def format(self, record: logging.LogRecord) -> str:
        color = self.COLORS.get(record.levelno, fg.default)

        record.levelname = color(record.levelname)
        record.name = fg.cyan(record.name)
        record.msg = color(str(record.msg))

        return super().format(record)
if __name__ == '__main__':
    logging.setLoggerClass(Logs)
    logger = logging.getLogger('slxd')

class SLXD(AutoShardedBot):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.extra = {}

        for entries, value in kwargs.items():
            logger.debug(f'Bot init arg: {entries}={value}')
            self.extra[entries] = value
        self.init_lxd()

    async def on_ready(self):
        logger.info(f'Logged in as {self.user} (ID: {self.user.id})')
        await self.load_cogs()
        logger.info(f'Loaded {len(self.cogs)} cogs ({len(self.tree.get_commands())} commands)')

    def init_lxd(self):
        self.clients = []
        for host in self.extra["hosts"]:
            logger.info(f'Initializing LXD client for host: {host}')
            # Here you can add code to initialize or verify connection to each LXD host
            client = pylxd.Client(endpoint=f'https://{host}', verify=False, cert=('certs/client.crt', 'certs/client.key'))
            logger.info(f"Trusted: {client.trusted}")
            self.clients.append(client)
        logger.info(f'Initialized {len(self.clients)} LXD clients.')

    async def load_cogs(self):
        for cog in os.listdir('./Cogs'):
            if cog.endswith('.py'): # and not cog.lower().startswith('[wip]'):
                try:
                    await self.load_extension(f'Cogs.{cog[:-3]}')
                    logger.info(f'Loaded cog: {cog}')
                except Exception as e:
                    logger.error(f'Failed to load cog {cog}: {e}')
        await self.tree.sync()

    async def on_error(self, event_method, /, *args, **kwargs):
        ctx = self.get_channel(self.extra['channels']['error']) or await self.fetch_channel(self.extra['channels']['error'])
        calllist = []
        view = ui.LayoutView()
        container = ui.Container()
        # Syntax: <@id>
        if ctx: 
            mentions = " ".join(f"<@{uid}>" for uid in self.extra["bugpings"])
            container.add_item(ui.TextDisplay(mentions))
            container.add_item(ui.Separator())
        else: 
            for id in self.extra['bugpings']:
                dmchannel = self.get_user(id).dm_channel
                if not dmchannel: dmchannel = await self.get_user(id).create_dm()
                calllist.append(dmchannel)
        container.add_item(ui.TextDisplay(f'# An error occurred!\n'
                                          f'```{traceback.format_exc()}```'))
        view.add_item(container)
        if ctx:
            await ctx.send(view=view)
        else:
            for channel in calllist:
                await channel.send(view=view)
        return await super().on_error(event_method, *args, **kwargs)
    
    async def close(self):
        for cog in self.cogs.values():
            if hasattr(cog, 'cleanup'):
                await cog.cleanup()
            logger.info(f'Unloaded cog: {cog.__class__.__name__}')
        return await super().close()

if __name__ == '__main__':
    # Load config
    with open('config.json') as f:
        config = json.load(f)

    # Initialize Discord bot
    intents = discord.Intents.all()
    bot = SLXD(command_prefix=config['prefix'] if config['prefix'] or config['prefix'] == '' else None, 
               intents=intents, 
               hosts=config['hosts'], 
               admin_role=config['admin_role'],
               channels=config['channels'])

    # Run the bot
    bot.run(config['token'], log_formatter=ColorFormatter('[%(asctime)s] %(levelname)s <%(name)s>: %(message)s'))