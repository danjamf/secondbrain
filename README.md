<p align="center">
  <img src="assets/banner.svg" alt="Second Brain Banner" width="100%">
</p>

A personal knowledge database with MCP (Model Context Protocol) interface and web dashboard. Store conversation summaries, project notes, decisions, and facts - then query them from any AI session.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              SECOND BRAIN                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐         ┌─────────────┐         ┌─────────────┐          │
│  │ Claude Code │         │ MCP Server  │         │   GitHub    │          │
│  │  / Desktop  │◀──MCP──▶│ (run_mcp.py)│◀──git──▶│   (repo)    │          │
│  └─────────────┘         └─────────────┘         └──────┬──────┘          │
│                                                         │                  │
│                                                    GitHub API              │
│                                                         │                  │
│  ┌─────────────┐         ┌─────────────┐         ┌──────▼──────┐          │
│  │   Browser   │◀──HTTP─▶│ API Gateway │◀───────▶│   Lambda    │          │
│  │   (Web UI)  │         └─────────────┘         │ (read-only) │          │
│  └─────────────┘                                 └─────────────┘          │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

**Data Flow:**
- **MCP Server** (local): Full read/write access via local git clone
- **Lambda** (AWS): Read-only access via GitHub API
- **GitHub**: Single source of truth, stores memories as Markdown files

## Features

- **Git-backed Storage**: Memories stored as Markdown files in a GitHub repo
- **Version History**: Every change is a git commit with full audit trail
- **4 Memory Types**: Conversations, Project Notes, Decisions, Facts
- **MCP Integration**: Works with Claude Code, Claude Desktop, and other MCP clients
- **Web Dashboard**: Browse, search, and manage memories
- **Tagging System**: Organize memories with tags
- **Full-text Search**: Search across titles and content
- **Offline Support**: MCP works with local clone, syncs when ready

## Quick Start

### 1. Create a Data Repository

Create a private GitHub repo for your memories (e.g., `secondbrain-data`).

### 2. Clone Both Repos

```bash
# Clone the Second Brain app
git clone https://github.com/YOUR_USER/secondbrain.git
cd secondbrain

# Clone your data repo nearby
git clone https://github.com/YOUR_USER/secondbrain-data.git ../secondbrain-data
```

### 3. Setup Python Environment

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
```

### 4. Run MCP Server

```bash
python run_mcp.py --repo ../secondbrain-data
```

## Memory Format

Memories are stored as Markdown files with YAML frontmatter:

```markdown
---
id: abc123
type: fact
title: Python GIL prevents true parallelism
source: claude-code
tags: [python, concurrency]
created_at: 2024-01-15T10:30:00Z
updated_at: 2024-01-15T10:30:00Z
---

The Global Interpreter Lock means only one thread executes Python bytecode at a time.
Use multiprocessing for CPU-bound parallelism.
```

## MCP Configuration

Add to your Claude Code/Desktop config:

```json
{
  "mcpServers": {
    "secondbrain": {
      "command": "/path/to/secondbrain/.venv/bin/python",
      "args": [
        "/path/to/secondbrain/run_mcp.py",
        "--repo", "/path/to/secondbrain-data"
      ]
    }
  }
}
```

### Options

| Argument | Description |
|----------|-------------|
| `--repo` | Path to the git repository for storing memories (required) |
| `--no-push` | Disable automatic push after commits (for testing) |

## MCP Tools

| Tool | Description |
|------|-------------|
| `store_memory` | Save a new memory (conversation, project_note, decision, fact) |
| `search_memories` | Search by text, type, or tag |
| `get_context` | Get memories relevant to a topic |
| `get_memory` | Get a specific memory by ID |
| `update_memory` | Update an existing memory |
| `delete_memory` | Delete a memory |
| `list_tags` | List all tags with counts |
| `get_stats` | Get storage statistics |
| `sync` | Pull latest changes from remote |

## AWS Deployment (Web Dashboard)

The Lambda provides a read-only web dashboard for browsing memories.

### Prerequisites

```bash
brew install aws-sam-cli
aws configure
```

### Deploy

```bash
cd deploy
./deploy.sh
```

You'll be prompted for:
- **Web password**: For dashboard authentication
- **GitHub owner**: Your GitHub username
- **GitHub token**: Personal access token with `repo` read access (for private repos)

### Environment Variables

| Variable | Description |
|----------|-------------|
| `SECONDBRAIN_WEB_PASSWORD` | Web UI password |
| `SECONDBRAIN_API_KEY` | API key (defaults to web password) |
| `SECONDBRAIN_GITHUB_OWNER` | GitHub username/org |
| `SECONDBRAIN_GITHUB_REPO` | Repo name (default: `secondbrain-data`) |
| `SECONDBRAIN_GITHUB_TOKEN` | GitHub token (required for private repos) |

### Estimated Costs

| Resource | Monthly Cost |
|----------|--------------|
| Lambda | ~$0 (free tier) |
| API Gateway | ~$1/million requests |
| **Total** | **< $1/month** |

## API Endpoints (Read-Only)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/stats` | Dashboard statistics |
| GET | `/api/memories` | List/search memories |
| GET | `/api/memories/{id}` | Get single memory |
| GET | `/api/tags` | List all tags |
| GET | `/api/sources` | List all sources |

## Project Structure

```
secondbrain/
├── src/
│   ├── api/           # FastAPI REST API (read-only)
│   ├── storage/       # Storage backends
│   │   ├── git_storage.py     # Local git storage (MCP)
│   │   └── github_storage.py  # GitHub API storage (Lambda)
│   ├── mcp/           # MCP server
│   └── web/           # Web UI templates
├── deploy/            # AWS SAM templates
├── run_mcp.py         # Start MCP server
└── lambda_handler.py  # AWS Lambda entry point

secondbrain-data/      # Your private data repo
└── memories/
    ├── abc123.md
    ├── def456.md
    └── ...
```

## License

MIT
