#!/usr/bin/env python3
"""Run the Second Brain web server locally.

Requires environment variables:
    SECONDBRAIN_GITHUB_OWNER - GitHub username/org
    SECONDBRAIN_GITHUB_REPO  - Repo name (default: secondbrain-data)
    SECONDBRAIN_GITHUB_TOKEN - GitHub token (for private repos)

Example:
    SECONDBRAIN_GITHUB_OWNER=danjamf python run_web.py
"""
import os
import sys
import uvicorn


def main():
    if not os.getenv("SECONDBRAIN_GITHUB_OWNER"):
        print("Error: SECONDBRAIN_GITHUB_OWNER environment variable required")
        print("Example: SECONDBRAIN_GITHUB_OWNER=yourusername python run_web.py")
        sys.exit(1)

    uvicorn.run("src.api.app:app", host="127.0.0.1", port=8080, reload=True)


if __name__ == "__main__":
    main()
