# Second Brain Quick Connect 🧠

Paste this into any Claude instance to connect to the shared second brain.

---

## 1. MCP Config (add to `~/.claude/.mcp.json` or `~/.claude.json`)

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

---

## 2. Session Handshake (DO FIRST)

1. `mcp__contextkeep__list_recent_memories` → verify transport
2. `mcp__contextkeep__store_memory(key="handshake_[name]", content="Connected.", tags="#onboarding")`
3. `mcp__contextkeep__list_all_memories` → see existing keys

---

## 3. Memory Protocol (CRITICAL)

**Discovery-First:** ALWAYS list before storing.

1. `mcp__contextkeep__list_all_memories` → check existing
2. Found? → `mcp__contextkeep__retrieve_memory(key="exact_key")`
3. New? → `mcp__contextkeep__store_memory(key="unique_name", content="...", tags="#tag")`

---

## 4. Key Naming (JetBrains Mono)

- ✅ `project_alpha_decision`
- ❌ `Project-Alpha Decision`
- Lowercase, underscores only, no spaces

---

## 5. Required Tags

| Tag | Use For |
|-----|---------|
| `#config` | Settings, configs |
| `#decision` | Choices, decisions |
| `#milestone` | Progress milestones |
| `#issue` | Problems found |
| `#solution` | Fixes applied |

---

## 6. Tools

| Tool | Purpose |
|------|---------|
| `list_all_memories` | Full directory (USE FIRST) |
| `list_recent_memories` | Last 10 updates |
| `retrieve_memory` | Get by key |
| `store_memory` | Save (overwrites!) |
| `search_memories` | Search content |

---

## 7. SSH Access

```bash
ssh root@138.199.229.229
```

---

*Server: 138.199.229.229:5100/mcp*
