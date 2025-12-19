import logging
import os
import uuid
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .extractor import extract_actions
from .harperdb_client import HarperDBClient

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


class MeetingCreateRequest(BaseModel):
    title: Optional[str] = None
    occurred_at: Optional[str] = Field(
        None, description="ISO8601 string describing when the meeting occurred"
    )
    raw_notes: str
    source: Optional[str] = None


class Action(BaseModel):
    id: str
    title: str
    owner: Optional[str] = None
    due_date: Optional[str] = None
    priority: Optional[str] = None
    status: str
    confidence: float


class MeetingCreateResponse(BaseModel):
    meeting_id: str
    actions: List[Action]


def get_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable {name}")
    return value


HARPERDB_URL = get_env("HARPERDB_URL")
HARPERDB_USERNAME = get_env("HARPERDB_USERNAME")
HARPERDB_PASSWORD = get_env("HARPERDB_PASSWORD")
HARPERDB_SCHEMA = os.getenv("HARPERDB_SCHEMA", "actions_app")

harper = HarperDBClient(
    url=HARPERDB_URL,
    username=HARPERDB_USERNAME,
    password=HARPERDB_PASSWORD,
    schema=HARPERDB_SCHEMA,
)

app = FastAPI(title="Meetings POC API", version="0.1.0")


@app.on_event("startup")
async def bootstrap_harperdb() -> None:
    await harper.ensure_schema_and_tables()


@app.on_event("shutdown")
async def shutdown() -> None:
    await harper.close()


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.post("/mcp/meetings.create", response_model=MeetingCreateResponse)
async def create_meeting(payload: MeetingCreateRequest) -> MeetingCreateResponse:
    meeting_id = str(uuid.uuid4())
    actions_raw = extract_actions(payload.raw_notes)

    actions: List[Action] = []
    for action in actions_raw:
        action_id = str(uuid.uuid4())
        actions.append(
            Action(
                id=action_id,
                title=action["title"],
                owner=action.get("owner"),
                due_date=action.get("due_date"),
                priority=action.get("priority"),
                status=action.get("status", "open"),
                confidence=float(action.get("confidence", 0.6)),
            )
        )

    meeting_record = {
        "meeting_id": meeting_id,
        "title": payload.title or "",
        "occurred_at": payload.occurred_at or "",
        "raw_notes": payload.raw_notes,
        "source": payload.source or "",
    }

    action_records = [
        {
            "id": action.id,
            "meeting_id": meeting_id,
            "title": action.title,
            "owner": action.owner or "",
            "due_date": action.due_date or "",
            "priority": action.priority or "",
            "status": action.status,
            "confidence": action.confidence,
        }
        for action in actions
    ]

    try:
        await harper.insert_meeting(meeting_record)
        await harper.insert_actions(action_records)
    except Exception as exc:
        logger.exception("Failed to persist meeting/actions")
        raise HTTPException(status_code=500, detail="Failed to persist meeting data") from exc

    return MeetingCreateResponse(meeting_id=meeting_id, actions=actions)
