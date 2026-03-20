# Kanban Job Board Design

**Date:** 2026-03-20
**Status:** Approved
**Approach:** Minimal Kanban Add-on (Approach A)

---

## Overview

Add a Kanban-style task board to ContextKeep WebUI for managing multi-agent workflows. Tasks stored as memories, enabling agent access via existing MCP tools.

---

## Architecture

```
ContextKeep/
├── webui.py              # Add /job-board route + task APIs
├── core/
│   ├── memory_manager.py # Existing (no changes)
│   └── task_manager.py   # NEW: Kanban logic
├── data/
│   └── tasks.db          # NEW: SQLite for column order
└── templates/
    ├── index.html        # Modify: Add Kanban button
    └── kanban.html       # NEW: Board template
```

---

## Columns

| Column | Purpose | Assignee |
|--------|---------|----------|
| 🔴 Blocked | Waiting on external (API keys, decisions) | — |
| 👤 Fabio's Queue | Human-only tasks | Fabio |
| 📋 Ready | Assigned, waiting to start | Any agent |
| ⚡ In Progress | Currently being worked | Assigned agent |
| ✅ Done | Completed this week | — |
| 📦 Archive | Older completed tasks | — |

---

## Data Model

### Task Memory Format
```json
{
  "key": "job_task_T003",
  "title": "Get Dev.to API key",
  "content": "Task details...",
  "tags": ["#task", "#high"],
  "column": "blocked",
  "position": 0,
  "assignee": "fabio",
  "priority": "high"
}
```

### SQLite Schema (tasks.db)
```sql
CREATE TABLE task_columns (
    task_key TEXT PRIMARY KEY,
    column_name TEXT NOT NULL,
    position INTEGER DEFAULT 0
);

CREATE TABLE task_metadata (
    task_key TEXT PRIMARY KEY,
    assignee TEXT,
    priority TEXT DEFAULT 'medium',
    due_date TEXT,
    FOREIGN KEY (task_key) REFERENCES task_columns(task_key)
);
```

---

## API Endpoints

| Endpoint | Method | Purpose |
|----------|--------|---------|
| `/job-board` | GET | Render Kanban board |
| `/api/tasks` | GET | List all tasks with column/position |
| `/api/tasks` | POST | Create task (memory + SQLite) |
| `/api/tasks/<key>/move` | PUT | Move task to column |
| `/api/tasks/<key>` | PUT | Update task |
| `/api/tasks/<key>` | DELETE | Delete task |
| `/api/tasks/sync` | POST | Sync memories → SQLite |

---

## UI Components

### Task Card
```
┌────────────────────┐
│ T-003        HIGH  │  ← Task ID + Priority
│ Get Dev.to API key │  ← Title (click to expand)
│ 👤 Fabio           │  ← Assignee badge
│ [→] [✓] [⋮]        │  ← Actions: Move, Done, Menu
└────────────────────┘
```

### Quick Actions
- **[→]** Move to next column
- **[✓]** Mark done
- **[⋮]** Menu (Edit, Delete, Archive)

### Drag & Drop
- HTML5 native drag and drop
- Drop zone highlights on hover
- Position saved to SQLite on drop

---

## Files to Create/Modify

| File | Action |
|------|--------|
| `webui.py` | Add routes + task API endpoints |
| `core/task_manager.py` | CREATE - Kanban logic |
| `templates/index.html` | Add Kanban view button |
| `templates/kanban.html` | CREATE - Board template |
| `static/js/kanban.js` | CREATE - Frontend logic |
| `static/css/style.css` | Add Kanban styles |

---

## Agent Integration

Agents use existing MCP tools:

```python
mcp__contextkeep__store_memory(
    key="job_task_NEW_ID",
    content="Task description",
    tags="#task,#high"
)
```

Task Manager auto-detects `job_task_` prefix and creates SQLite entry.

---

## Error Handling

| Scenario | Handling |
|----------|----------|
| Task memory deleted | UI shows "not found", removes on refresh |
| Invalid column | Defaults to "ready" |
| Concurrent updates | Last write wins |
| Missing assignee | Shows "Unassigned" badge |

---

## Design Decisions

1. **Minimal approach** - Quick to build, easy to iterate
2. **SQLite for ordering** - Simpler than updating multiple memories
3. **Agent-compatible** - Tasks as memories, agents can read/write
4. **Both interactions** - Drag-and-drop + quick action buttons
6. **No auto-refresh** - Manual sync button, simpler implementation

---

*Approved: 2026-03-20*