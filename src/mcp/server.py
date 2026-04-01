import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from src.db import get_db_context, init_db, Memory, Tag, Source, MemoryType

server = Server("secondbrain")

# API key set via CLI argument
_api_key: str | None = None


def set_api_key(key: str):
    """Set the API key (called from run_mcp.py with CLI arg)."""
    global _api_key
    _api_key = key


def is_authenticated() -> bool:
    """Check if a valid API key has been provided."""
    return _api_key is not None and len(_api_key) > 0


def get_or_create_tag(db, name: str) -> Tag:
    tag = db.query(Tag).filter(Tag.name == name.lower().strip()).first()
    if not tag:
        tag = Tag(name=name.lower().strip())
        db.add(tag)
        db.flush()
    return tag


def get_or_create_source(db, name: str) -> Source:
    source = db.query(Source).filter(Source.name == name).first()
    if not source:
        source = Source(name=name)
        db.add(source)
        db.flush()
    return source


@server.list_tools()
async def list_tools():
    return [
        Tool(
            name="store_memory",
            description="Store a new memory in the second brain. Use this to save conversation summaries, project notes, decisions, or facts.",
            inputSchema={
                "type": "object",
                "properties": {
                    "type": {
                        "type": "string",
                        "enum": ["conversation", "project_note", "decision", "fact"],
                        "description": "Type of memory: conversation (AI session summary), project_note (technical learnings), decision (rationale log), fact (personal wiki)"
                    },
                    "title": {
                        "type": "string",
                        "description": "Brief title for the memory"
                    },
                    "content": {
                        "type": "string",
                        "description": "The full content/details of the memory"
                    },
                    "context": {
                        "type": "string",
                        "description": "Optional additional context (e.g., project name, date, participants)"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Tags for categorization"
                    },
                    "source": {
                        "type": "string",
                        "description": "Source of this memory (e.g., 'claude-code', 'chatgpt', 'manual')"
                    }
                },
                "required": ["type", "title", "content"]
            }
        ),
        Tool(
            name="search_memories",
            description="Search the second brain for relevant memories by text, type, or tags.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Text to search for in titles and content"
                    },
                    "type": {
                        "type": "string",
                        "enum": ["conversation", "project_note", "decision", "fact"],
                        "description": "Filter by memory type"
                    },
                    "tag": {
                        "type": "string",
                        "description": "Filter by tag"
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum results to return (default 10)"
                    }
                }
            }
        ),
        Tool(
            name="get_context",
            description="Get relevant context from the second brain for a topic. Returns memories most related to the query.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "Topic to get context for"
                    },
                    "include_types": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Memory types to include (default: all)"
                    }
                },
                "required": ["topic"]
            }
        ),
        Tool(
            name="list_tags",
            description="List all tags in the second brain with their usage counts.",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        Tool(
            name="get_stats",
            description="Get statistics about the second brain contents.",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
        Tool(
            name="update_memory",
            description="Update an existing memory in the second brain.",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "ID of the memory to update"
                    },
                    "title": {
                        "type": "string",
                        "description": "New title (optional)"
                    },
                    "content": {
                        "type": "string",
                        "description": "New content (optional)"
                    },
                    "context": {
                        "type": "string",
                        "description": "New context (optional)"
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "New tags - replaces existing tags (optional)"
                    }
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="delete_memory",
            description="Delete a memory from the second brain.",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "integer",
                        "description": "ID of the memory to delete"
                    }
                },
                "required": ["id"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    if not is_authenticated():
        return [TextContent(type="text", text=json.dumps({
            "error": "Unauthorized",
            "message": "Server not authenticated. API key required via --api-key argument."
        }, indent=2))]

    init_db()

    if name == "store_memory":
        with get_db_context() as db:
            memory_type = MemoryType(arguments["type"])
            source = get_or_create_source(db, arguments.get("source", "mcp")) if arguments.get("source") else None
            tags = [get_or_create_tag(db, t) for t in arguments.get("tags", [])]

            memory = Memory(
                type=memory_type,
                title=arguments["title"],
                content=arguments["content"],
                context=arguments.get("context"),
                source=source,
                tags=tags,
            )
            db.add(memory)
            db.flush()
            result = {"status": "stored", "id": memory.id, "title": memory.title}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "search_memories":
        with get_db_context() as db:
            query = db.query(Memory)

            if arguments.get("type"):
                query = query.filter(Memory.type == MemoryType(arguments["type"]))
            if arguments.get("tag"):
                query = query.join(Memory.tags).filter(Tag.name == arguments["tag"].lower())
            if arguments.get("query"):
                search_term = f"%{arguments['query']}%"
                query = query.filter(
                    (Memory.title.ilike(search_term)) | (Memory.content.ilike(search_term))
                )

            limit = arguments.get("limit", 10)
            memories = query.order_by(Memory.created_at.desc()).limit(limit).all()
            result = [m.to_dict() for m in memories]
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "get_context":
        with get_db_context() as db:
            topic = arguments["topic"]
            include_types = arguments.get("include_types")

            query = db.query(Memory)
            if include_types:
                query = query.filter(Memory.type.in_([MemoryType(t) for t in include_types]))

            search_term = f"%{topic}%"
            memories = query.filter(
                (Memory.title.ilike(search_term)) |
                (Memory.content.ilike(search_term)) |
                (Memory.context.ilike(search_term))
            ).order_by(Memory.created_at.desc()).limit(10).all()

            result = {
                "topic": topic,
                "memories_found": len(memories),
                "memories": [m.to_dict() for m in memories]
            }
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "list_tags":
        with get_db_context() as db:
            from sqlalchemy import func
            tags = db.query(Tag.name, func.count(Memory.id).label("count")).join(
                Memory.tags
            ).group_by(Tag.name).order_by(func.count(Memory.id).desc()).all()
            result = [{"name": t.name, "count": t.count} for t in tags]
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "get_stats":
        with get_db_context() as db:
            from sqlalchemy import func
            total = db.query(func.count(Memory.id)).scalar() or 0
            by_type = db.query(Memory.type, func.count(Memory.id)).group_by(Memory.type).all()
            result = {
                "total_memories": total,
                "by_type": {t.value: c for t, c in by_type}
            }
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "update_memory":
        with get_db_context() as db:
            memory = db.query(Memory).filter(Memory.id == arguments["id"]).first()
            if not memory:
                return [TextContent(type="text", text=json.dumps({
                    "error": "Not found",
                    "message": f"Memory with id {arguments['id']} not found"
                }, indent=2))]

            if "title" in arguments:
                memory.title = arguments["title"]
            if "content" in arguments:
                memory.content = arguments["content"]
            if "context" in arguments:
                memory.context = arguments["context"]
            if "tags" in arguments:
                memory.tags = [get_or_create_tag(db, t) for t in arguments["tags"]]

            db.flush()
            result = {"status": "updated", "memory": memory.to_dict()}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "delete_memory":
        with get_db_context() as db:
            memory = db.query(Memory).filter(Memory.id == arguments["id"]).first()
            if not memory:
                return [TextContent(type="text", text=json.dumps({
                    "error": "Not found",
                    "message": f"Memory with id {arguments['id']} not found"
                }, indent=2))]

            title = memory.title
            db.delete(memory)
            result = {"status": "deleted", "id": arguments["id"], "title": title}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
