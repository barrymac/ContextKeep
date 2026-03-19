# ContextKeep UI Setup Guide

## Overview

ContextKeep has two components:
1. **MCP Server** (port 5100) - For agent memory access
2. **WebUI** (port 5000) - Human-friendly memory management

---

## Server Details

| Property | Value |
|----------|-------|
| Hostname | `clawdbot steve` (138.199.229.229) |
| User | `root` |
| SSH Alias | `steve` (in `~/.ssh/config`) |
| Project Path | `/root/ContextKeep/` |
| Data Path | `/root/ContextKeep/data/memories/` |

---

## Running Services

| Port | Service | Status |
|------|---------|--------|
| 5000 | ContextKeep WebUI | Running (via nohup) |
| 5100 | ContextKeep MCP Server | Running (systemd: `contextkeep.service`) |
| 8080 | Docker proxy | Running |

---

## Access Options

### Option 1: Server WebUI via SSH Tunnel

Connect to the server's WebUI through an SSH tunnel:

```bash
./connect-webui.sh
```

Or manually:
```bash
ssh -L 5000:localhost:5000 root@138.199.229.229 -N
```

Then open: http://localhost:5000

**Pros:**
- Direct access to live server data
- No sync needed
- Changes are immediate

**Cons:**
- Requires active SSH connection
- Dependent on server availability

---

### Option 2: Local WebUI with Synced Data

Sync server data locally and run WebUI:

```bash
./sync-from-server.sh
```

This will:
1. Download all memories from server
2. Ask if you want to start local WebUI
3. Run WebUI at http://localhost:5000

**Pros:**
- Works offline
- Local backup of all data
- Independent of server

**Cons:**
- Need to sync to get latest changes
- Changes need to be pushed back to server

---

### Option 3: Push Local Changes to Server

If you make changes locally and want to sync back:

```bash
./push-to-server.sh
```

**Warning:** This overwrites server data!

---

## Scripts Reference

### `connect-webui.sh`
Creates SSH tunnel to access remote WebUI locally.

```
Usage: ./connect-webui.sh
Opens: http://localhost:5000
Stop: Ctrl+C
```

### `sync-from-server.sh`
Backs up server memories to local and optionally starts local WebUI.

```
Usage: ./sync-from-server.sh
Downloads to: ~/Documents/ContextKeep/data/memories/
Prompts: Start local WebUI? (y/n)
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

**File structure:**
```
ContextKeep/
├── data/
│   └── memories/
│       ├── 08df86450d3ddb1de10e235340b339a9.json
│       ├── 139c8a8169df0235ae0062831b18392d.json
│       └── ...
├── core/
│   └── memory_manager.py
├── server.py          # MCP server
├── webui.py           # Web UI
└── venv/              # Python virtual environment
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

# Start WebUI manually
ssh root@138.199.229.229 "cd /root/ContextKeep && source venv/bin/activate && nohup venv/bin/python webui.py --host 0.0.0.0 --port 5000 > /tmp/webui.log 2>&1 &"
```

---

## Files Created

| File | Purpose |
|------|---------|
| `connect-webui.sh` | SSH tunnel to server WebUI |
| `sync-from-server.sh` | Backup server data locally |
| `push-to-server.sh` | Push local data to server |
| `docs/my-ui/my-ui.md` | This documentation |

---

*Last updated: 2026-03-18*