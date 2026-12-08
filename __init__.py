"""Tools — спільні списки й інші хелпери в Home Assistant.

Кожен спільний список стає сутністю todo (двосторонньо: зміни з HA йдуть у Tools, з Tools — живими
подіями в HA). Дії: імпорт наявного todo-списку, нова сторінка, посилання-ключ.
"""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.typing import ConfigType

from .api import ToolsApi
from .const import CONF_TOKEN, CONF_URL, DOMAIN
from .coordinator import ToolsCoordinator
from .services import async_setup_services

PLATFORMS = [Platform.TODO]
CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type ToolsConfigEntry = ConfigEntry[ToolsCoordinator]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ToolsConfigEntry) -> bool:
    api = ToolsApi(async_get_clientsession(hass), entry.data[CONF_URL], entry.data[CONF_TOKEN])
    coordinator = ToolsCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    entry.async_create_background_task(hass, coordinator.listen(), f"{DOMAIN}_events")
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ToolsConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
