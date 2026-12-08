"""Константи інтеграції «Tools»."""
from __future__ import annotations

DOMAIN = "bobojka_tools"

CONF_URL = "url"
CONF_TOKEN = "token"

ATTR_ENTRY = "config_entry_id"
ATTR_SOURCE = "source"
ATTR_SLUG = "slug"
ATTR_TITLE = "title"
ATTR_KIND = "kind"
ATTR_INCLUDE_DONE = "include_completed"
ATTR_ROLE = "role"
ATTR_DAYS = "days"
ATTR_MAX_USES = "max_uses"
ATTR_LABEL = "label"

KINDS = ["list", "poll", "matrix"]
ROLES = ["viewer", "contributor", "editor"]

# подія HA на кожну зміну сторінки (для автоматизацій)
EVENT_CHANGED = f"{DOMAIN}_page_changed"
