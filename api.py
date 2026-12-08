"""Клієнт REST API Tools (/api/v1, Bearer-токен)."""
from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any
from urllib.parse import quote, urlsplit

import aiohttp

from homeassistant.util.json import json_loads


class ToolsError(Exception):
    """Tools відповів помилкою або недоступний."""


class ToolsAuthError(ToolsError):
    """Токен недійсний або відкликаний."""


def base_url(url: str) -> str:
    """Лише схема і хост: «https://tools.example.com/p/x» → «https://tools.example.com»."""
    parts = urlsplit(url.strip())
    return f"{parts.scheme}://{parts.netloc}"


class ToolsApi:
    def __init__(self, session: aiohttp.ClientSession, url: str, token: str) -> None:
        self._session = session
        self.url = base_url(url)
        self._headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async def request(self, method: str, path: str, *, json: Any = None, params: dict | None = None) -> Any:
        try:
            async with self._session.request(
                method,
                f"{self.url}/api/v1{path}",
                json=json,
                params={k: v for k, v in (params or {}).items() if v is not None},
                headers=self._headers,
                timeout=aiohttp.ClientTimeout(total=20),
            ) as r:
                if r.status == 401:
                    raise ToolsAuthError("недійсний токен")
                text = await r.text()
                try:
                    body = json_loads(text) if text.strip() else None
                except ValueError:
                    raise ToolsError(
                        f"відповідь не від API Tools (HTTP {r.status}, {r.content_type}) — перевір адресу"
                    ) from None
                if r.status >= 400:
                    msg = body.get("error") if isinstance(body, dict) else None
                    raise ToolsError(msg or text.strip()[:200] or f"HTTP {r.status}")
                return body
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            raise ToolsError(f"Tools недоступний: {e}") from e

    # --- читання
    async def health(self) -> dict:
        h = await self.request("GET", "/health")
        if not isinstance(h, dict) or h.get("status") != "ok" or h.get("service") != "tools":
            raise ToolsError("за цією адресою не Tools")
        return h

    async def me(self) -> dict:
        return await self.request("GET", "/me")

    async def pages(self, kind: str | None = None) -> list[dict]:
        return await self.request("GET", "/pages", params={"kind": kind}) or []

    async def page(self, slug: str) -> dict:
        return await self.request("GET", f"/pages/{quote(slug)}")

    # --- зміни
    async def create_page(self, kind: str, title: str) -> dict:
        return await self.request("POST", "/pages", json={"kind": kind, "title": title})

    async def action(self, slug: str, action: str, fields: dict | None = None) -> dict:
        body = {k: v for k, v in (fields or {}).items() if v is not None}
        return await self.request("POST", f"/pages/{quote(slug)}/actions/{action}", json=body)

    async def create_link(self, slug: str, body: dict) -> dict:
        return await self.request(
            "POST", f"/pages/{quote(slug)}/links", json={k: v for k, v in body.items() if v is not None}
        )

    # --- живі оновлення
    async def events(self) -> AsyncIterator[str]:
        """Адреси (slug) змінених сторінок із /api/v1/events (SSE); «*» — оновити все."""
        async with self._session.get(
            f"{self.url}/api/v1/events",
            headers={**self._headers, "Accept": "text/event-stream"},
            timeout=aiohttp.ClientTimeout(total=None, sock_read=90),
        ) as r:
            if r.status == 401:
                raise ToolsAuthError("недійсний токен")
            if r.status >= 400:
                raise ToolsError(f"HTTP {r.status}")
            async for raw in r.content:
                line = raw.decode("utf-8", "replace").strip()
                if line.startswith("data:"):
                    yield line[5:].strip()
