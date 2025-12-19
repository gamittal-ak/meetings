import logging
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)


class HarperDBClient:
    def __init__(self, url: str, username: str, password: str, schema: str):
        self.url = url.rstrip("/")
        self.username = username
        self.password = password
        self.schema = schema
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(auth=(self.username, self.password), timeout=10)
        return self._client

    async def close(self) -> None:
        if self._client:
            await self._client.aclose()
            self._client = None

    async def _request(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        client = await self._get_client()
        response = await client.post(self.url, json=payload)
        response.raise_for_status()
        data = response.json()
        if isinstance(data, dict) and data.get("error"):
            raise RuntimeError(f"HarperDB error: {data['error']}")
        return data

    async def ensure_schema_and_tables(self) -> None:
        await self._ensure_schema()
        await self._ensure_table("meetings", "meeting_id")
        await self._ensure_table("actions", "id")

    async def _ensure_schema(self) -> None:
        try:
            await self._request({"operation": "describe_schema", "schema": self.schema})
            return
        except Exception as exc:
            logger.info("Creating schema %s (%s)", self.schema, exc)

        await self._request({"operation": "create_schema", "schema": self.schema})

    async def _ensure_table(self, table: str, hash_attribute: str) -> None:
        try:
            await self._request({"operation": "describe_table", "schema": self.schema, "table": table})
            return
        except Exception as exc:
            logger.info("Creating table %s.%s (%s)", self.schema, table, exc)

        await self._request(
            {
                "operation": "create_table",
                "schema": self.schema,
                "table": table,
                "hash_attribute": hash_attribute,
            }
        )

    async def insert_meeting(self, meeting_record: Dict[str, Any]) -> None:
        await self._request(
            {
                "operation": "insert",
                "schema": self.schema,
                "table": "meetings",
                "records": [meeting_record],
            }
        )

    async def insert_actions(self, action_records: List[Dict[str, Any]]) -> None:
        if not action_records:
            return
        await self._request(
            {
                "operation": "insert",
                "schema": self.schema,
                "table": "actions",
                "records": action_records,
            }
        )
