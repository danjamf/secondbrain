import base64
import os
import secrets
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Header, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import func

from ..db import get_db, Memory, Tag, Source, MemoryType

router = APIRouter()

API_KEY = os.getenv("SECONDBRAIN_API_KEY")
WEB_PASSWORD = os.getenv("SECONDBRAIN_WEB_PASSWORD") or API_KEY


def verify_auth(
    request: Request,
    x_api_key: Optional[str] = Header(None),
):
    """Verify auth via X-API-Key header OR Basic Auth."""
    if not API_KEY and not WEB_PASSWORD:
        # No auth configured = disabled (local dev mode)
        return True

    # Check X-API-Key header first
    if x_api_key and API_KEY:
        if secrets.compare_digest(x_api_key, API_KEY):
            return True

    # Check Basic Auth header (for web UI requests)
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("Basic ") and WEB_PASSWORD:
        try:
            encoded = auth_header[6:]
            decoded = base64.b64decode(encoded).decode("utf-8")
            _, password = decoded.split(":", 1)
            if secrets.compare_digest(password, WEB_PASSWORD):
                return True
        except Exception:
            pass

    raise HTTPException(status_code=401, detail="Unauthorized")


class MemoryCreate(BaseModel):
    type: MemoryType
    title: str
    content: str
    context: Optional[str] = None
    source: Optional[str] = None
    tags: list[str] = []


class MemoryUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None
    context: Optional[str] = None
    tags: Optional[list[str]] = None


class MemoryResponse(BaseModel):
    id: int
    type: str
    title: str
    content: str
    context: Optional[str]
    source: Optional[str]
    tags: list[str]
    created_at: str
    updated_at: str


def get_or_create_tag(db: Session, name: str) -> Tag:
    tag = db.query(Tag).filter(Tag.name == name.lower().strip()).first()
    if not tag:
        tag = Tag(name=name.lower().strip())
        db.add(tag)
        db.flush()
    return tag


def get_or_create_source(db: Session, name: str) -> Source:
    source = db.query(Source).filter(Source.name == name).first()
    if not source:
        source = Source(name=name)
        db.add(source)
        db.flush()
    return source


@router.post("/memories", response_model=MemoryResponse)
def create_memory(memory: MemoryCreate, db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    source = get_or_create_source(db, memory.source) if memory.source else None
    tags = [get_or_create_tag(db, t) for t in memory.tags]

    db_memory = Memory(
        type=memory.type,
        title=memory.title,
        content=memory.content,
        context=memory.context,
        source=source,
        tags=tags,
    )
    db.add(db_memory)
    db.commit()
    db.refresh(db_memory)
    return db_memory.to_dict()


@router.get("/memories", response_model=list[MemoryResponse])
def list_memories(
    request: Request,
    type: Optional[MemoryType] = None,
    tag: Optional[str] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    db: Session = Depends(get_db),
    _auth: bool = Depends(verify_auth),
):
    query = db.query(Memory)

    if type:
        query = query.filter(Memory.type == type)
    if tag:
        query = query.join(Memory.tags).filter(Tag.name == tag.lower())
    if source:
        query = query.join(Memory.source).filter(Source.name == source)
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (Memory.title.ilike(search_term)) | (Memory.content.ilike(search_term))
        )

    memories = query.order_by(Memory.created_at.desc()).offset(offset).limit(limit).all()
    return [m.to_dict() for m in memories]


@router.get("/memories/{memory_id}", response_model=MemoryResponse)
def get_memory(memory_id: int, db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    memory = db.query(Memory).filter(Memory.id == memory_id).first()
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory.to_dict()


@router.put("/memories/{memory_id}", response_model=MemoryResponse)
def update_memory(memory_id: int, update: MemoryUpdate, db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    memory = db.query(Memory).filter(Memory.id == memory_id).first()
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")

    if update.title is not None:
        memory.title = update.title
    if update.content is not None:
        memory.content = update.content
    if update.context is not None:
        memory.context = update.context
    if update.tags is not None:
        memory.tags = [get_or_create_tag(db, t) for t in update.tags]

    db.commit()
    db.refresh(memory)
    return memory.to_dict()


@router.delete("/memories/{memory_id}")
def delete_memory(memory_id: int, db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    memory = db.query(Memory).filter(Memory.id == memory_id).first()
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    db.delete(memory)
    db.commit()
    return {"status": "deleted"}


@router.get("/tags")
def list_tags(db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    tags = db.query(Tag.name, func.count(Memory.id).label("count")).join(
        Memory.tags
    ).group_by(Tag.name).order_by(func.count(Memory.id).desc()).all()
    return [{"name": t.name, "count": t.count} for t in tags]


@router.get("/sources")
def list_sources(db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    sources = db.query(Source.name, func.count(Memory.id).label("count")).outerjoin(
        Memory
    ).group_by(Source.name).all()
    return [{"name": s.name, "count": s.count} for s in sources]


@router.get("/stats")
def get_stats(db: Session = Depends(get_db), _auth: bool = Depends(verify_auth)):
    total = db.query(func.count(Memory.id)).scalar()
    by_type = db.query(Memory.type, func.count(Memory.id)).group_by(Memory.type).all()

    recent = db.query(Memory).order_by(Memory.created_at.desc()).limit(5).all()

    today = datetime.utcnow().date()
    today_count = db.query(func.count(Memory.id)).filter(
        func.date(Memory.created_at) == today
    ).scalar()

    return {
        "total_memories": total or 0,
        "by_type": {t.value: c for t, c in by_type},
        "today_count": today_count or 0,
        "recent": [{"id": m.id, "title": m.title, "type": m.type.value} for m in recent],
    }
