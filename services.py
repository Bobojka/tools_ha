"""Дії: імпорт наявного todo-списку HA у Tools, нова сторінка, посилання-ключ."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv

from .api import ToolsError
from .const import (
    ATTR_DAYS,
    ATTR_ENTRY,
    ATTR_INCLUDE_DONE,
    ATTR_KIND,
    ATTR_LABEL,
    ATTR_MAX_USES,
    ATTR_ROLE,
    ATTR_SLUG,
    ATTR_SOURCE,
    ATTR_TITLE,
    DOMAIN,
    KINDS,
    ROLES,
)
from .coordinator import ToolsCoordinator

IMPORT = vol.Schema(
    {
        vol.Optional(ATTR_ENTRY): cv.string,
        vol.Required(ATTR_SOURCE): cv.entity_domain("todo"),
        vol.Optional(ATTR_SLUG): cv.string,
        vol.Optional(ATTR_TITLE): cv.string,
        vol.Optional(ATTR_INCLUDE_DONE, default=False): cv.boolean,
    }
)
CREATE = vol.Schema(
    {
        vol.Optional(ATTR_ENTRY): cv.string,
        vol.Required(ATTR_KIND): vol.In(KINDS),
        vol.Required(ATTR_TITLE): cv.string,
    }
)
LINK = vol.Schema(
    {
        vol.Optional(ATTR_ENTRY): cv.string,
        vol.Required(ATTR_SLUG): cv.string,
        vol.Optional(ATTR_ROLE, default="contributor"): vol.In(ROLES),
        vol.Optional(ATTR_LABEL): cv.string,
        vol.Optional(ATTR_DAYS): vol.All(vol.Coerce(int), vol.Range(min=1, max=3650)),
        vol.Optional(ATTR_MAX_USES): vol.All(vol.Coerce(int), vol.Range(min=1, max=1000)),
    }
)


def _coordinator(hass: HomeAssistant, call: ServiceCall) -> ToolsCoordinator:
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.state is ConfigEntryState.LOADED
        and (ATTR_ENTRY not in call.data or e.entry_id == call.data[ATTR_ENTRY])
    ]
    if not entries:
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="not_loaded")
    return entries[0].runtime_data


def _api_error(e: ToolsError) -> HomeAssistantError:
    return HomeAssistantError(
        translation_domain=DOMAIN, translation_key="api_error", translation_placeholders={"error": str(e)}
    )


def async_setup_services(hass: HomeAssistant) -> None:
    async def import_todo(call: ServiceCall) -> ServiceResponse:
        c = _coordinator(hass, call)
        source = call.data[ATTR_SOURCE]
        statuses = ["needs_action", "completed"] if call.data[ATTR_INCLUDE_DONE] else ["needs_action"]
        resp = await hass.services.async_call(
            "todo", "get_items", {"entity_id": source, "status": statuses}, blocking=True, return_response=True
        )
        items = (resp or {}).get(source, {}).get("items", [])
        try:
            if slug := call.data.get(ATTR_SLUG):
                page = await c.api.page(slug)
                if page["kind"] != "list":
                    raise ServiceValidationError(f"«{slug}» — не список")
            else:
                state = hass.states.get(source)
                title = call.data.get(ATTR_TITLE) or (state.name if state else source)
                page = await c.api.create_page("list", title)
            for it in items:
                await c.api.action(
                    page["slug"],
                    "add",
                    {
                        "title": it.get("summary") or "—",
                        "note": it.get("description"),
                        "done": it.get("status") == "completed",
                    },
                )
        except ToolsError as e:
            raise _api_error(e) from e
        await c.async_request_refresh()
        return {"slug": page["slug"], "url": page["url"], "imported": len(items)}

    async def create_page(call: ServiceCall) -> ServiceResponse:
        c = _coordinator(hass, call)
        try:
            page = await c.api.create_page(call.data[ATTR_KIND], call.data[ATTR_TITLE])
        except ToolsError as e:
            raise _api_error(e) from e
        await c.async_request_refresh()
        return {"slug": page["slug"], "url": page["url"]}

    async def create_link(call: ServiceCall) -> ServiceResponse:
        c = _coordinator(hass, call)
        try:
            link = await c.api.create_link(
                call.data[ATTR_SLUG],
                {
                    "role": call.data[ATTR_ROLE],
                    "label": call.data.get(ATTR_LABEL),
                    "days": call.data.get(ATTR_DAYS),
                    "max_uses": call.data.get(ATTR_MAX_USES),
                },
            )
        except ToolsError as e:
            raise _api_error(e) from e
        return {"url": link["url"], "id": link["id"]}

    hass.services.async_register(DOMAIN, "import_todo", import_todo, IMPORT, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, "create_page", create_page, CREATE, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(
        DOMAIN, "create_share_link", create_link, LINK, supports_response=SupportsResponse.ONLY
    )
