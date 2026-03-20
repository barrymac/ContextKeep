# ContextKeep UI Setup Guide

## Overview

ContextKeep has two components:
1. **MCP Server** (port 5100) - For agent memory access
2. **WebUI** (port 5001) - Human-friendly memory management + Kanban Job Board

> **Note:** Port 5001 used instead of 5000 due to macOS AirPlay Receiver blocking port 5000.

---

## Features

### Memory Manager
- View, create, edit, delete memories
- Search by title, key, or content
- Grid/List/Calendar views
- Sidebar with server/agent grouping

### Kanban Job Board
- 6-column task management: 🔴 Blocked → 👤 Fabio's Queue → 📋 Ready → ⚡ In Progress → ✅ Done → 📦 Archive
- Drag-and-drop task cards
- Priority badges (High/Medium/Low)
- Assignee tracking (Fabio, Steve, Scout, Claude Code)
- Tasks stored as memories with `job_task_` prefix
- Access: http://localhost:5001/job-board

---

## Server Details

| Property | Value |
|----------|-------|
| Hostname | `clawdbot steve` (138.199.229.229) |
| User | `root` |
| SSH Alias | `steve` (in `~/.ssh/config`) |
| Project Path | `/root/ContextKeep/` |
| Data Path | `/root/ContextKeep/data/memories/` |
| Tasks DB | `/root/ContextKeep/data/tasks.db` |

---

## Running Services

| Port | Service | Status |
|------|---------|--------|
| 5001 | ContextKeep WebUI | Running (via nohup) |
| 5100 | ContextKeep MCP Server | Running (systemd: `contextkeep.service`) |
| 8080 | Docker proxy | Running |

---

## Access Options

### Option 1: Local WebUI (Recommended)

Run locally with synced data:

```bash
./start-local-webui.sh
```

Opens at: http://localhost:5001

Features:
- Memory Manager at `/`
- Kanban Job Board at `/job-board`

---

### Option 2: Server WebUI via SSH Tunnel (LEGACY)

> ⚠️ **Warning:** The remote server does NOT have the Kanban Job Board feature. Use Option 1 (Local WebUI) for full features.

Connect to the server's WebUI through an SSH tunnel:

```bash
./connect-webui.sh
```

Opens at: http://localhost:5001

**Note:** Tunnel maps remote 5000 → local 5001 to avoid AirPlay conflict.

---

### Option 3: Sync Data from Server

```bash
./sync-from-server.sh
```

Downloads all memories from server to local, then prompts to start WebUI on port 5001.

---

### Option 4: Push Local Changes to Server

```bash
./push-to-server.sh
```

**Warning:** This overwrites server data!

---

## Scripts Reference

### `start-local-webui.sh`
Starts local WebUI on port 5001.

```
Usage: ./start-local-webui.sh
Opens: http://localhost:5001 (Memory Manager + Kanban Board)
Stop: Ctrl+C
```

### `sync-from-server.sh`
Backs up server memories to local, then prompts to start WebUI.

```
Usage: ./sync-from-server.sh
Downloads to: ~/Documents/ContextKeep/data/memories/
Prompts: Start local WebUI? (y/n)
Opens: http://localhost:5001 (if yes)
```

### `connect-webui.sh`
Creates SSH tunnel to access remote WebUI locally (port 5001).

> ⚠️ **Warning:** Remote server does NOT have Kanban feature. Use start-local-webui.sh instead.

```
Usage: ./connect-webui.sh
Opens: http://localhost:5001 (remote - no Kanban)
Stop: Ctrl+C
```

### `push-to-server.sh`
Uploads local memories to server (use with caution).

```
Usage: ./push-to-server.sh
Warning: Overwrites server data!
Prompts: Continue? (y/n)
```

---

## Data Storage

Memories are stored as JSON files with MD5-hashed filenames.
Tasks are stored in SQLite for column ordering + memories for content.

**File structure:**
```
ContextKeep/
├── data/
│   ├── memories/
│   │   ├── 08df86450d3ddb1de10e235340b339a9.json
│   │   └── ...
│   └── tasks.db           # Kanban task positions
├── core/
│   ├── memory_manager.py
│   └── task_manager.py    # Kanban logic
├── templates/
│   ├── index.html         # Memory Manager
│   └── kanban.html        # Job Board
├── static/
│   ├── css/style.css
│   └── js/
│       ├── app.js         # Memory Manager
│       └── kanban.js      # Job Board
├── server.py              # MCP server
├── webui.py               # Web UI + API
└── venv/                  # Python virtual environment
```

**Memory JSON format:**
```json
{
  "key": "memory_key_name",
  "title": "Human Readable Title",
  "content": "Memory content...",
  "tags": ["#tag1", "#tag2"],
  "created_at": "2026-03-18T14:14:00+00:00",
  "updated_at": "2026-03-18T14:14:00+00:00",
  "lines": 10,
  "chars": 250
}
```

---

## MCP Access

For agents (Claude, OpenClaw, etc.):

**Config for mcporter (`~/.mcporter/mcporter.json`):**
```json
{
  "mcpServers": {
    "contextkeep": {
      "type": "http",
      "url": "http://138.199.229.229:5100/mcp"
    }
  }
}
```

**Config for OpenClaw (`~/.openclaw/mcp.json`):**
```json
{
  "mcpServers": {
    "contextkeep": {
      "type": "http",
      "url": "http://138.199.229.229:5100/mcp"
    }
  }
}
```

**Available MCP tools:**
- `mcp__contextkeep__store_memory` - Save a memory
- `mcp__contextkeep__retrieve_memory` - Get by key
- `mcp__contextkeep__list_all_memories` - Full directory
- `mcp__contextkeep__list_recent_memories` - Last 10 updates
- `mcp__contextkeep__search_memories` - Search by query

---

## Scout Doctor Setup

Scout Doctor server (91.99.213.115) is configured to use ContextKeep.

**Verified working:**
```
mcporter list
- contextkeep (5 tools, 0.2s)
```

**Namespace prefix:** `scout_doctor_*`

---

## Troubleshooting

### WebUI not accessible
1. Check if service is running: `ssh root@138.199.229.229 "ss -tlnp | grep 5000"`
2. Check logs: `ssh root@138.199.229.229 "tail -20 /tmp/webui.log"`

### MCP connection fails
1. Check if MCP server running: `ssh root@138.199.229.229 "systemctl status contextkeep.service"`
2. Test endpoint: `curl -H "Accept: text/event-stream" http://138.199.229.229:5100/mcp`

### Sync fails
1. Check SSH connection: `ssh root@138.199.229.229 "echo OK"`
2. Check rsync installed: `which rsync`

---

## Quick Commands

```bash
# SSH to server
ssh root@138.199.229.229

# Check MCP service
ssh root@138.199.229.229 "systemctl status contextkeep.service"

# Check WebUI process
ssh root@138.199.229.229 "ps aux | grep webui"

# Count memories
ssh root@138.199.229.229 "ls /root/ContextKeep/data/memories/ | wc -l"

# Restart MCP server
ssh root@138.199.229.229 "systemctl restart contextkeep.service"

# Start WebUI locally
source venv/bin/activate && python webui.py

# Run tests
source venv/bin/activate && pytest tests/ -v
```

---

## Kanban Job Board API

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/job-board` | GET | Render Kanban board |
| `/api/tasks` | GET | List all tasks |
| `/api/tasks` | POST | Create task |
| `/api/tasks/<key>/move` | PUT | Move task to column |
| `/api/tasks/<key>` | PUT | Update task |
| `/api/tasks/<key>` | DELETE | Delete task |
| `/api/tasks/sync` | POST | Sync memories → SQLite |

**Task key format:** `job_task_<identifier>`

---

## Files Created

| File | Purpose |
|------|---------|
| `start-local-webui.sh` | Start local WebUI on port 5001 |
| `connect-webui.sh` | SSH tunnel to server WebUI |
| `sync-from-server.sh` | Backup server data locally |
| `push-to-server.sh` | Push local data to server |
| `docs/my-ui/my-ui.md` | This documentation |

---

*Last updated: 2026-03-20*