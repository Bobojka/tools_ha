"""Налаштування з інтерфейсу: адреса Tools + токен (Tools → Акаунт → Токени API)."""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import ToolsApi, ToolsAuthError, ToolsError, base_url
from .const import CONF_TOKEN, CONF_URL, DOMAIN

TOKEN = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
URL = TextSelector(TextSelectorConfig(type=TextSelectorType.URL))


async def _check(hass, url: str, token: str) -> tuple[dict[str, str], str | None]:
    """Помилки форми й ім'я користувача токена."""
    api = ToolsApi(async_get_clientsession(hass), url, token)
    try:
        await api.health()
        me = await api.me()
    except ToolsAuthError:
        return {"base": "invalid_auth"}, None
    except ToolsError:
        return {"base": "cannot_connect"}, None
    return {}, me.get("name")


def _url_ok(url: str) -> bool:
    return url.startswith(("http://", "https://")) and not url.endswith("://")


class ToolsConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            url = base_url(user_input[CONF_URL])
            token = user_input[CONF_TOKEN].strip()
            if not _url_ok(url):
                errors[CONF_URL] = "bad_url"
            else:
                errors, name = await _check(self.hass, url, token)
                if not errors:
                    # один Tools може бути підключений кількома користувачами
                    await self.async_set_unique_id(f"{url.lower()}#{name}")
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"Tools ({name})", data={CONF_URL: url, CONF_TOKEN: token}
                    )
        schema = vol.Schema({vol.Required(CONF_URL): URL, vol.Required(CONF_TOKEN): TOKEN})
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {}),
            errors=errors,
        )

    async def async_step_reconfigure(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            url = base_url(user_input[CONF_URL])
            token = user_input[CONF_TOKEN].strip()
            if not _url_ok(url):
                errors[CONF_URL] = "bad_url"
            else:
                errors, _ = await _check(self.hass, url, token)
                if not errors:
                    return self.async_update_reload_and_abort(entry, data={CONF_URL: url, CONF_TOKEN: token})
        schema = vol.Schema({vol.Required(CONF_URL): URL, vol.Required(CONF_TOKEN): TOKEN})
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(schema, user_input or {CONF_URL: entry.data[CONF_URL]}),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            token = user_input[CONF_TOKEN].strip()
            errors, _ = await _check(self.hass, entry.data[CONF_URL], token)
            if not errors:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_TOKEN: token})
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_TOKEN): TOKEN}),
            description_placeholders={"url": entry.data[CONF_URL]},
            errors=errors,
        )
