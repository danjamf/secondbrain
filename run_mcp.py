#!/usr/bin/env python3
"""Run the Second Brain MCP server."""
import argparse
import asyncio
import src.mcp.server as mcp_server

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Second Brain MCP Server")
    parser.add_argument("--api-key", required=True, help="API key for authentication")
    args = parser.parse_args()

    mcp_server.set_api_key(args.api_key)
    asyncio.run(mcp_server.main())
