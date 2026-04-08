"""API routes for Second Brain (read-only, backed by GitHub)."""
import base64
import os
import secrets
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Header, Request
from pydantic import BaseModel

from ..storage.github_storage import GitHubStorage
from ..storage.git_storage import MemoryType

router = APIRouter()

# Auth config
API_KEY = os.getenv("SECONDBRAIN_API_KEY")
WEB_PASSWORD = os.getenv("SECONDBRAIN_WEB_PASSWORD") or API_KEY

# GitHub config
GITHUB_OWNER = os.getenv("SECONDBRAIN_GITHUB_OWNER", "")
GITHUB_REPO = os.getenv("SECONDBRAIN_GITHUB_REPO", "secondbrain-data")
GITHUB_BRANCH = os.getenv("SECONDBRAIN_GITHUB_BRANCH", "main")
GITHUB_TOKEN = os.getenv("SECONDBRAIN_GITHUB_TOKEN")

# Storage singleton
_storage: Optional[GitHubStorage] = None


def get_storage() -> GitHubStorage:
    """Get the GitHub storage instance."""
    global _storage
    if _storage is None:
        if not GITHUB_OWNER:
            raise HTTPException(
                status_code=500,
                detail="SECONDBRAIN_GITHUB_OWNER environment variable not set"
            )
        _storage = GitHubStorage(
            owner=GITHUB_OWNER,
            repo=GITHUB_REPO,
            branch=GITHUB_BRANCH,
            token=GITHUB_TOKEN,
        )
    return _storage


def verify_auth(
    request: Request,
    x_api_key: Optional[str] = Header(None),
):
    """Verify auth via X-API-Key header OR Basic Auth."""
    if not API_KEY and not WEB_PASSWORD:
        return True

    if x_api_key and API_KEY:
        if secrets.compare_digest(x_api_key, API_KEY):
            return True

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


class MemoryResponse(BaseModel):
    id: str
    type: str
    title: str
    content: str
    context: Optional[str]
    source: Optional[str]
    tags: list[str]
    created_at: str
    updated_at: str


@router.get("/memories", response_model=list[MemoryResponse])
def list_memories(
    type: Optional[str] = None,
    tag: Optional[str] = None,
    source: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = Query(default=50, le=200),
    offset: int = 0,
    storage: GitHubStorage = Depends(get_storage),
    _auth: bool = Depends(verify_auth),
):
    memory_type = MemoryType(type) if type else None
    memories = storage.search(
        query=search,
        memory_type=memory_type,
        tag=tag,
        source=source,
        limit=limit,
        offset=offset,
    )
    return [m.to_dict() for m in memories]


@router.get("/memories/{memory_id}", response_model=MemoryResponse)
def get_memory(
    memory_id: str,
    storage: GitHubStorage = Depends(get_storage),
    _auth: bool = Depends(verify_auth),
):
    memory = storage.get(memory_id)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory.to_dict()


@router.get("/tags")
def list_tags(
    storage: GitHubStorage = Depends(get_storage),
    _auth: bool = Depends(verify_auth),
):
    return storage.get_tags()


@router.get("/sources")
def list_sources(
    storage: GitHubStorage = Depends(get_storage),
    _auth: bool = Depends(verify_auth),
):
    return storage.get_sources()


@router.get("/stats")
def get_stats(
    storage: GitHubStorage = Depends(get_storage),
    _auth: bool = Depends(verify_auth),
):
    return storage.get_stats()
