"""Кожен спільний список із Tools — рідна сутність todo: додати, позначити, змінити, видалити.

Назва пункту → summary, нотатка → description, «готово» → completed. Голоси й «беру» — в атрибутах.
"""
from __future__ import annotations

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .api import ToolsError
from .const import DOMAIN
from .coordinator import ToolsCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator: ToolsCoordinator = entry.runtime_data
    known: set[int] = set()

    @callback
    def add_new() -> None:
        new = [pid for pid in (coordinator.data or {}) if pid not in known]
        known.update(new)
        if new:
            async_add_entities(ToolsListTodo(coordinator, pid) for pid in new)

    add_new()
    entry.async_on_unload(coordinator.async_add_listener(add_new))


class ToolsListTodo(CoordinatorEntity[ToolsCoordinator], TodoListEntity):
    _attr_icon = "mdi:format-list-checks"
    # назва сутності = назва списку (без префікса пристрою «Tools»)
    _attr_has_entity_name = False
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(self, coordinator: ToolsCoordinator, page_id: int) -> None:
        super().__init__(coordinator)
        self._page_id = page_id
        entry = coordinator.config_entry
        self._attr_unique_id = f"{entry.entry_id}_list_{page_id}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="Tools",
            manufacturer="Bobojka",
            sw_version=coordinator.version,
            configuration_url=coordinator.api.url,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def _page(self) -> dict | None:
        return (self.coordinator.data or {}).get(self._page_id)

    @property
    def available(self) -> bool:
        return super().available and self._page is not None

    @property
    def name(self) -> str | None:
        p = self._page
        return p["title"] if p else None

    @property
    def extra_state_attributes(self) -> dict:
        p = self._page
        if not p:
            return {}
        return {
            "slug": p["slug"],
            "url": p["url"],
            "role": p["role"],
            "votes": {i["title"]: i["votes"] for i in p["data"]["items"] if i["votes"]},
            "claimed": {i["title"]: i["claimed_by"] for i in p["data"]["items"] if i["claimed_by"]},
        }

    @property
    def todo_items(self) -> list[TodoItem] | None:
        p = self._page
        if not p:
            return None
        return [
            TodoItem(
                uid=str(i["id"]),
                summary=i["title"],
                status=TodoItemStatus.COMPLETED if i["done"] else TodoItemStatus.NEEDS_ACTION,
                description=i.get("note"),
            )
            for i in p["data"]["items"]
        ]

    def _current(self, uid: str) -> dict | None:
        p = self._page
        return next((i for i in p["data"]["items"] if str(i["id"]) == uid), None) if p else None

    async def _call(self, action: str, fields: dict) -> None:
        p = self._page
        if not p:
            raise HomeAssistantError("список недоступний")
        try:
            await self.coordinator.api.action(p["slug"], action, fields)
        except ToolsError as e:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="api_error",
                translation_placeholders={"error": str(e)},
            ) from e

    async def async_create_todo_item(self, item: TodoItem) -> None:
        await self._call(
            "add",
            {
                "title": (item.summary or "").strip(),
                "note": item.description,
                "done": item.status == TodoItemStatus.COMPLETED,
            },
        )
        await self.coordinator.async_request_refresh()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        cur = self._current(item.uid or "") or {}
        fields: dict = {"id": int(item.uid)}
        if item.summary is not None and item.summary != cur.get("title"):
            fields["title"] = item.summary
        if item.description != cur.get("note"):
            fields["note"] = item.description or ""
        if len(fields) > 1:
            await self._call("edit", fields)
        done = item.status == TodoItemStatus.COMPLETED
        if item.status is not None and done != cur.get("done"):
            await self._call("set_done", {"id": int(item.uid), "done": done})
        await self.coordinator.async_request_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        for uid in uids:
            await self._call("delete", {"id": int(uid)})
        await self.coordinator.async_request_refresh()
