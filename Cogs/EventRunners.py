import discord
from discord.ext.commands import Cog, AutoShardedBot
import asyncio
import watchdog
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
import os
import logging
import traceback

async def setup(bot: AutoShardedBot):
    await bot.add_cog(EventRunners(bot))

from watchdog.events import FileSystemEventHandler
logger = logging.getLogger('Events')

class CogCheckers(FileSystemEventHandler):
    def __init__(self, bot: AutoShardedBot):
        self.bot = bot

    def on_any_event(self, event):
        if not event.event_type in ['modified', 'moved', 'deleted', 'created', 'deleted']:
            return
        logger.info(f"File system event detected: {event.event_type} on {event.src_path}")
        return super().on_any_event(event)

    def _run(self, coro):
        asyncio.run_coroutine_threadsafe(coro, self.bot.loop)

    def on_moved(self, event):
        if event.is_directory:
            return

        if not event.src_path.endswith(".py") or not event.dest_path.endswith(".py"):
            return

        old_name = os.path.splitext(os.path.basename(event.src_path))[0]
        new_name = os.path.splitext(os.path.basename(event.dest_path))[0]

        async def task():
            try:
                old_ext = f"Cogs.{old_name}"
                new_ext = f"Cogs.{new_name}"

                # unloaddsdsd
                if old_ext in self.bot.extensions:
                    await self.bot.unload_extension(old_ext)
                    logger.info(f"Unloaded renamed cog: {old_name}")

                # loadeydeds
                await self.bot.load_extension(new_ext)
                logger.info(f"Loaded renamed cog: {new_name}")

            except Exception:
                logger.error(
                    f"Error handling cog rename {old_name} -> {new_name}:\n"
                    f"{traceback.format_exc()}"
                )

        self._run(task())

    def on_modified(self, event):
        if event.is_directory or not event.src_path.endswith(".py"):
            return

        cog_name = os.path.splitext(os.path.basename(event.src_path))[0]

        async def task():
            try:
                ext = f"Cogs.{cog_name}"
                try:
                    await self.bot.reload_extension(ext)
                except Exception:
                    await self.bot.load_extension(ext)
                logger.info(f"Reloaded cog: {cog_name}")
            except Exception:
                logger.error(
                    f"Error reloading cog {cog_name}:\n{traceback.format_exc()}"
                )

        self._run(task())

    
    def on_deleted(self, event):
        if event.is_directory or not event.src_path.endswith(".py"):
            return
        cog_name = os.path.splitext(os.path.basename(event.src_path))[0]
        async def task(): # Unloads
            try:
                ext = f"Cogs.{cog_name}"
                if cog_name in self.bot.cogs:
                    await self.bot.unload_extension(ext)
                    logger.info(f"Unloaded cog: {cog_name}")
            except Exception:
                logger.error(
                    f"Error unloading cog {cog_name}:\n{traceback.format_exc()}"
                )
        self._run(task())
        return super().on_deleted(event)

class EventRunners(Cog):
    def __init__(self, bot: AutoShardedBot):
        self.bot = bot
        self.loop = self.bot.loop
    
    async def hot_reloader(self):
        """Hot reloads cogs (on change, for files tagged [WIP] only)"""
        await self.bot.wait_until_ready()
        event_handler = CogCheckers(self.bot)
        self.observer = Observer()
        self.observer.schedule(event_handler, path='./Cogs/', recursive=False)
        self.observer.start()

    async def cog_load(self):
        self.loop.create_task(self.hot_reloader())
        return await super().cog_load()
    
    async def cog_unload(self):
        self.observer.stop()
        self.observer.join()
        return await super().cog_unload()
