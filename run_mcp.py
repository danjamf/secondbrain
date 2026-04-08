#!/usr/bin/env python3
"""Run the Second Brain MCP server with git-based storage."""
import argparse
import asyncio
import src.mcp.server as mcp_server


def main():
    parser = argparse.ArgumentParser(description="Second Brain MCP Server")
    parser.add_argument(
        "--repo",
        required=True,
        help="Path to the git repository for storing memories"
    )
    parser.add_argument(
        "--no-push",
        action="store_true",
        help="Disable automatic push after commits (useful for testing)"
    )
    args = parser.parse_args()

    mcp_server.configure(args.repo, auto_push=not args.no_push)
    asyncio.run(mcp_server.main())


if __name__ == "__main__":
    main()
