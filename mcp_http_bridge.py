#!/usr/bin/env python3
"""
MCP HTTP Bridge - Connects local MCP clients to a remote Second Brain API.

Usage:
    python mcp_http_bridge.py --url https://xxx.execute-api.us-east-1.amazonaws.com/prod --api-key YOUR_KEY
"""
import argparse
import asyncio
import json
import sys

import httpx
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent

server = Server("secondbrain-remote")

# Set via CLI args
API_URL: str = ""
API_KEY: str = ""


def get_headers():
    return {"X-API-Key": API_KEY} if API_KEY else {}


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
                    "title": {"type": "string", "description": "Brief title for the memory"},
                    "content": {"type": "string", "description": "The full content/details of the memory"},
                    "context": {"type": "string", "description": "Optional additional context"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "Tags for categorization"},
                    "source": {"type": "string", "description": "Source of this memory"}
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
                    "query": {"type": "string", "description": "Text to search for"},
                    "type": {"type": "string", "enum": ["conversation", "project_note", "decision", "fact"]},
                    "tag": {"type": "string", "description": "Filter by tag"},
                    "limit": {"type": "integer", "description": "Maximum results (default 10)"}
                }
            }
        ),
        Tool(
            name="get_context",
            description="Get relevant context from the second brain for a topic.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {"type": "string", "description": "Topic to get context for"},
                    "include_types": {"type": "array", "items": {"type": "string"}}
                },
                "required": ["topic"]
            }
        ),
        Tool(
            name="list_tags",
            description="List all tags in the second brain with their usage counts.",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="get_stats",
            description="Get statistics about the second brain contents.",
            inputSchema={"type": "object", "properties": {}}
        ),
        Tool(
            name="update_memory",
            description="Update an existing memory in the second brain.",
            inputSchema={
                "type": "object",
                "properties": {
                    "id": {"type": "integer", "description": "ID of the memory to update"},
                    "title": {"type": "string", "description": "New title (optional)"},
                    "content": {"type": "string", "description": "New content (optional)"},
                    "context": {"type": "string", "description": "New context (optional)"},
                    "tags": {"type": "array", "items": {"type": "string"}, "description": "New tags (optional)"}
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
                    "id": {"type": "integer", "description": "ID of the memory to delete"}
                },
                "required": ["id"]
            }
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict):
    async with httpx.AsyncClient() as client:
        try:
            if name == "store_memory":
                resp = await client.post(
                    f"{API_URL}/api/memories",
                    json=arguments,
                    headers=get_headers(),
                    timeout=30
                )
                resp.raise_for_status()
                result = {"status": "stored", **resp.json()}

            elif name == "search_memories":
                params = {k: v for k, v in arguments.items() if v is not None}
                resp = await client.get(
                    f"{API_URL}/api/memories",
                    params=params,
                    headers=get_headers(),
                    timeout=30
                )
                resp.raise_for_status()
                result = resp.json()

            elif name == "get_context":
                params = {"search": arguments["topic"]}
                if arguments.get("include_types"):
                    params["type"] = arguments["include_types"][0]
                resp = await client.get(
                    f"{API_URL}/api/memories",
                    params=params,
                    headers=get_headers(),
                    timeout=30
                )
                resp.raise_for_status()
                memories = resp.json()
                result = {
                    "topic": arguments["topic"],
                    "memories_found": len(memories),
                    "memories": memories
                }

            elif name == "list_tags":
                resp = await client.get(f"{API_URL}/api/tags", headers=get_headers(), timeout=30)
                resp.raise_for_status()
                result = resp.json()

            elif name == "get_stats":
                resp = await client.get(f"{API_URL}/api/stats", headers=get_headers(), timeout=30)
                resp.raise_for_status()
                result = resp.json()

            elif name == "update_memory":
                memory_id = arguments.pop("id")
                resp = await client.put(
                    f"{API_URL}/api/memories/{memory_id}",
                    json=arguments,
                    headers=get_headers(),
                    timeout=30
                )
                resp.raise_for_status()
                result = {"status": "updated", "memory": resp.json()}

            elif name == "delete_memory":
                resp = await client.delete(
                    f"{API_URL}/api/memories/{arguments['id']}",
                    headers=get_headers(),
                    timeout=30
                )
                resp.raise_for_status()
                result = {"status": "deleted", "id": arguments["id"]}

            else:
                result = {"error": f"Unknown tool: {name}"}

        except httpx.HTTPStatusError as e:
            result = {"error": f"HTTP {e.response.status_code}", "detail": e.response.text}
        except Exception as e:
            result = {"error": str(e)}

    return [TextContent(type="text", text=json.dumps(result, indent=2))]


async def main():
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="MCP HTTP Bridge for Second Brain")
    parser.add_argument("--url", required=True, help="API URL (e.g., https://xxx.execute-api.us-east-1.amazonaws.com/prod)")
    parser.add_argument("--api-key", required=True, help="API key for authentication")
    args = parser.parse_args()

    API_URL = args.url.rstrip("/")
    API_KEY = args.api_key

    asyncio.run(main())
