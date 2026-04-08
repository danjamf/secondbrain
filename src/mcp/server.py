"""MCP server for Second Brain with git-based storage."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

from src.storage import GitStorage, Memory, MemoryType

server = Server("secondbrain")

# Configuration set via CLI arguments
_repo_path: str | None = None
_auto_push: bool = True


def configure(repo_path: str, auto_push: bool = True):
    """Configure the storage (called from run_mcp.py with CLI args)."""
    global _repo_path, _auto_push
    _repo_path = repo_path
    _auto_push = auto_push


def get_storage() -> GitStorage:
    """Get the configured storage instance."""
    if not _repo_path:
        raise RuntimeError("Storage not configured. Set repo path via --repo argument.")
    return GitStorage(_repo_path)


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
                        "type": "string",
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
                        "type": "string",
                        "description": "ID of the memory to delete"
                    }
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="get_memory",
            description="Get a specific memory by its ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {
                        "type": "string",
                        "description": "ID of the memory to retrieve"
                    }
                },
                "required": ["id"]
            }
        ),
        Tool(
            name="sync",
            description="Pull latest changes from the remote repository.",
            inputSchema={
                "type": "object",
                "properties": {}
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    try:
        storage = get_storage()
    except RuntimeError as e:
        return [TextContent(type="text", text=json.dumps({
            "error": "Not configured",
            "message": str(e)
        }, indent=2))]

    if name == "store_memory":
        memory = Memory(
            id="",  # Will be generated
            type=MemoryType(arguments["type"]),
            title=arguments["title"],
            content=arguments["content"],
            context=arguments.get("context"),
            source=arguments.get("source", "mcp"),
            tags=arguments.get("tags", []),
        )
        stored = storage.store(memory, auto_push=_auto_push)
        result = {"status": "stored", "id": stored.id, "title": stored.title}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "search_memories":
        memory_type = MemoryType(arguments["type"]) if arguments.get("type") else None
        memories = storage.search(
            query=arguments.get("query"),
            memory_type=memory_type,
            tag=arguments.get("tag"),
            limit=arguments.get("limit", 10),
        )
        result = [m.to_dict() for m in memories]
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "get_context":
        topic = arguments["topic"]
        include_types = arguments.get("include_types")

        memories = storage.search(query=topic, limit=10)

        if include_types:
            type_set = {MemoryType(t) for t in include_types}
            memories = [m for m in memories if m.type in type_set]

        result = {
            "topic": topic,
            "memories_found": len(memories),
            "memories": [m.to_dict() for m in memories]
        }
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "list_tags":
        result = storage.get_tags()
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "get_stats":
        result = storage.get_stats()
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "update_memory":
        updates = {}
        if "title" in arguments:
            updates["title"] = arguments["title"]
        if "content" in arguments:
            updates["content"] = arguments["content"]
        if "context" in arguments:
            updates["context"] = arguments["context"]
        if "tags" in arguments:
            updates["tags"] = arguments["tags"]

        memory = storage.update(arguments["id"], updates, auto_push=_auto_push)
        if not memory:
            return [TextContent(type="text", text=json.dumps({
                "error": "Not found",
                "message": f"Memory with id {arguments['id']} not found"
            }, indent=2))]

        result = {"status": "updated", "memory": memory.to_dict()}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "delete_memory":
        memory = storage.delete(arguments["id"], auto_push=_auto_push)
        if not memory:
            return [TextContent(type="text", text=json.dumps({
                "error": "Not found",
                "message": f"Memory with id {arguments['id']} not found"
            }, indent=2))]

        result = {"status": "deleted", "id": arguments["id"], "title": memory.title}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    elif name == "get_memory":
        memory = storage.get(arguments["id"])
        if not memory:
            return [TextContent(type="text", text=json.dumps({
                "error": "Not found",
                "message": f"Memory with id {arguments['id']} not found"
            }, indent=2))]
        return [TextContent(type="text", text=json.dumps(memory.to_dict(), indent=2))]

    elif name == "sync":
        storage.pull()
        result = {"status": "synced", "message": "Pulled latest changes from remote"}
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    return [TextContent(type="text", text=f"Unknown tool: {name}")]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
