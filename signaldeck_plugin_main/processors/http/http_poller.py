import asyncio
import math
from signaldeck_plugin_main.data_sources import HttpPollDataSource
from .record_input import RecordInput


class HttpPoller(RecordInput):
    def __init__(self, name, config, ctx, valueProvider, collect_data):
        super().__init__(name, config, ctx, valueProvider, collect_data)
        if config.get("source", {}).get("type", "local") == "local":
            self._source = HttpPollDataSource(config, self.ingest_raw, ctx)

    def get_asyncio_tasks(self, collect_data):
        return [self._poll_loop()] if collect_data and hasattr(self, "_source") else []

    def _fetch(self):
        return self._source.fetch()

    async def poll_once(self):
        payload = await asyncio.to_thread(self._fetch)
        return self.ingest(payload)

    async def _poll_loop(self):
        while True:
            try:
                await self.poll_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                self.logger.exception("HTTP polling failed for %s", self.name)
            await asyncio.sleep(self._source.interval)
