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
│  LOCAL MODE                           AWS MODE                              │
│  ──────────                           ────────                              │
│                                                                             │
│  ┌─────────────┐                      ┌─────────────┐                      │
│  │ Claude Code │                      │ Claude Code │                      │
│  │   / Desktop │                      │   / Desktop │                      │
│  └──────┬──────┘                      └──────┬──────┘                      │
│         │ MCP (stdio)                        │ MCP (stdio)                 │
│         ▼                                    ▼                              │
│  ┌─────────────┐                      ┌─────────────┐                      │
│  │ MCP Server  │                      │ HTTP Bridge │                      │
│  │ (run_mcp.py)│                      │  (local)    │                      │
│  └──────┬──────┘                      └──────┬──────┘                      │
│         │                                    │ HTTPS                       │
│         ▼                                    ▼                              │
│  ┌─────────────┐                      ┌─────────────┐    ┌─────────────┐  │
│  │   SQLite    │                      │ API Gateway │───▶│   Lambda    │  │
│  │  (local)    │                      └─────────────┘    │  (FastAPI)  │  │
│  └─────────────┘                                         └──────┬──────┘  │
│                                                                  │         │
│  ┌─────────────┐                                         ┌──────▼──────┐  │
│  │   Web UI    │◀── http://localhost:8080                │     EFS     │  │
│  │ (FastAPI)   │                                         │  (SQLite)   │  │
│  └─────────────┘                                         └─────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Features

- **4 Memory Types**: Conversations, Project Notes, Decisions, Facts
- **MCP Integration**: Works with Claude Code, Claude Desktop, and other MCP clients
- **Web Dashboard**: Browse, search, and manage memories
- **Tagging System**: Organize memories with tags
- **Full-text Search**: Search across titles and content
- **AWS Deployable**: Lambda + EFS for ~$1-3/month hosting

## Quick Start (Local)

```bash
# Setup
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run web UI
python run_web.py
# Open http://localhost:8080

# Run MCP server (for Claude Code/Desktop)
python run_mcp.py --api-key YOUR_SECRET_KEY
```

## MCP Configuration

### Local MCP Server

Add to your Claude Desktop config (`~/Library/Application Support/Claude/claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "secondbrain": {
      "command": "/path/to/secondbrain/.venv/bin/python",
      "args": [
        "/path/to/secondbrain/run_mcp.py",
        "--api-key", "your-secret-key"
      ]
    }
  }
}
```

### Remote (AWS) via HTTP Bridge

```json
{
  "mcpServers": {
    "secondbrain": {
      "command": "/path/to/secondbrain/.venv/bin/python",
      "args": [
        "/path/to/secondbrain/mcp_http_bridge.py",
        "--url", "https://xxx.execute-api.us-west-2.amazonaws.com/prod",
        "--api-key", "your-password"
      ]
    }
  }
}
```

## MCP Tools

| Tool | Description |
|------|-------------|
| `store_memory` | Save a new memory (conversation, project_note, decision, fact) |
| `search_memories` | Search by text, type, or tag |
| `get_context` | Get memories relevant to a topic |
| `update_memory` | Update an existing memory |
| `delete_memory` | Delete a memory |
| `list_tags` | List all tags with counts |
| `get_stats` | Get database statistics |

## AWS Deployment

### Prerequisites

```bash
brew install aws-sam-cli
aws configure
```

### Deploy

```bash
cd deploy
sam build
sam deploy --guided
```

### Estimated Costs

| Resource | Monthly Cost |
|----------|--------------|
| Lambda | ~$0 (free tier) |
| EFS | ~$0.30/GB stored |
| API Gateway | ~$1/million requests |
| **Total** | **~$1-3/month** |

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/stats` | Dashboard statistics |
| GET | `/api/memories` | List/search memories |
| POST | `/api/memories` | Create memory |
| GET | `/api/memories/{id}` | Get single memory |
| PUT | `/api/memories/{id}` | Update memory |
| DELETE | `/api/memories/{id}` | Delete memory |
| GET | `/api/tags` | List all tags |

## Authentication

- **Web UI**: HTTP Basic Auth (username ignored, password required)
- **API**: `X-API-Key` header or Basic Auth
- **MCP**: `--api-key` CLI argument

Set via environment variables:
- `SECONDBRAIN_WEB_PASSWORD` - Web UI password
- `SECONDBRAIN_API_KEY` - API key (defaults to web password)

## Project Structure

```
secondbrain/
├── src/
│   ├── api/          # FastAPI REST API
│   ├── db/           # SQLAlchemy models
│   ├── mcp/          # MCP server
│   └── web/          # Web UI templates
├── deploy/           # AWS SAM templates
├── run_web.py        # Start web server
├── run_mcp.py        # Start MCP server
├── mcp_http_bridge.py # Remote MCP bridge
└── lambda_handler.py # AWS Lambda entry point
```

## License

MIT
