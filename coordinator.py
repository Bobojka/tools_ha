"""Списки з Tools для HA: усі доступні сторінки типу list з пунктами; оновлення — за подіями SSE."""
from __future__ import annotations

import asyncio
from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ToolsApi, ToolsAuthError, ToolsError
from .const import DOMAIN, EVENT_CHANGED

_LOGGER = logging.getLogger(__name__)

# запасне опитування, якщо потік подій мовчить
POLL = timedelta(minutes=10)


class ToolsCoordinator(DataUpdateCoordinator[dict[int, dict]]):
    """data: id сторінки → сторінка (з data.items)."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, api: ToolsApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=POLL,
            request_refresh_debouncer=Debouncer(hass, _LOGGER, cooldown=1.0, immediate=True),
        )
        self.api = api
        self.version: str | None = None
        self.user: str | None = None

    async def _async_setup(self) -> None:
        try:
            self.version = (await self.api.health()).get("version")
            self.user = (await self.api.me()).get("name")
        except ToolsAuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except ToolsError as e:
            raise UpdateFailed(str(e)) from e

    async def _async_update_data(self) -> dict[int, dict]:
        try:
            pages = await self.api.pages("list")
            full = await asyncio.gather(*(self.api.page(p["slug"]) for p in pages))
        except ToolsAuthError as e:
            raise ConfigEntryAuthFailed(str(e)) from e
        except ToolsError as e:
            raise UpdateFailed(str(e)) from e
        return {p["id"]: p for p in full}

    def by_slug(self, slug: str) -> dict | None:
        return next((p for p in (self.data or {}).values() if p["slug"] == slug), None)

    async def listen(self) -> None:
        """Слухає /api/v1/events і оновлюється на зміни; при обриві — перепідключення."""
        delay = 5
        while True:
            try:
                async for slug in self.api.events():
                    delay = 5
                    if slug != "*":
                        self.hass.bus.async_fire(EVENT_CHANGED, {"slug": slug})
                    await self.async_request_refresh()
            except ToolsAuthError:
                _LOGGER.warning("Tools: токен відкликано, живі оновлення зупинено")
                return
            except (ToolsError, asyncio.TimeoutError, OSError) as e:
                _LOGGER.debug("Tools: потік подій обірвався: %s", e)
            await asyncio.sleep(delay)
            delay = min(delay * 2, 300)
            await self.async_request_refresh()
