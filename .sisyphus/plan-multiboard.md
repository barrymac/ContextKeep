# Plan: Multi-Board Kanban Support

## Objective
Add multi-board support to ContextKeep's Kanban system so each project (freebeer, legalease, infra/metal, etc.) can have its own board — enabling eventual migration off Trello.

## Context
- **Repo**: `/home/orangepi/src/ai/ContextKeep` — branch `feature/multiboard`
- **Remote**: https://github.com/barrymac/ContextKeep
- **Upstream**: https://github.com/fabiofurlano/ContextKeep (original)
- **Test deployment**: `contextkeep-test` namespace, LB `192.168.10.180`
- **Image**: `reg.coining.it/contextkeep-v2` — build with `docker buildx use multiarch && docker buildx build --platform linux/amd64 --push`

## Current State (Single-Board)
- `task_manager.py`: one `kanban.db`, tables `task_columns` + `task_metadata` — no board concept
- `webui.py`: routes `/api/tasks`, `/api/tasks/<key>/move`, `/api/tasks/sync` — no board ID
- `kanban.js` + `kanban.html`: single board hardcoded, calls `/api/tasks` directly
- Task memory keys: `job_task_<id>` prefix — no board namespace

## Design Decisions

### Board storage: SQLite (same DB, new tables)
Add a `boards` table to existing `kanban.db`. Each board has an ID, name, and custom columns config.

### URL scheme: `/board/<board_id>` 
- `/job-board` — redirects to `/board/default` (backward compat)
- `/board/<board_id>` — renders that board
- `/api/boards` — list/create boards
- `/api/boards/<board_id>` — get/update/delete board
- `/api/boards/<board_id>/tasks` — all task routes scoped to board

### Task keys: `job_task_<board_id>_<task_id>`
- Maintains memory storage compatibility
- Board is inferable from the key prefix

### Default board
On first boot, create a `default` board ("General") automatically — backward compat for existing `job_task_` memories.

### Columns: per-board configurable
Store as JSON in the `boards` table. Default: `['blocked', 'ready', 'in_progress', 'done', 'archive']`. Each board can have its own column names.

---

## Task 1: Update `task_manager.py`

### Schema additions to `kanban.db`

Add `boards` table:
```sql
CREATE TABLE IF NOT EXISTS boards (
    board_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT DEFAULT '',
    columns TEXT NOT NULL DEFAULT '["blocked","ready","in_progress","done","archive"]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

Add `board_id` column to `task_columns`:
```sql
-- Migrate existing tasks to 'default' board
ALTER TABLE task_columns ADD COLUMN board_id TEXT NOT NULL DEFAULT 'default';
ALTER TABLE task_metadata ADD COLUMN board_id TEXT NOT NULL DEFAULT 'default';
```

### New `TaskManager` methods

```python
# Board CRUD
create_board(board_id, name, description='', columns=None) -> dict
get_board(board_id) -> dict | None
list_boards() -> list[dict]
update_board(board_id, name=None, description=None, columns=None) -> dict
delete_board(board_id) -> bool

# Scoped task queries (all existing methods gain optional board_id param)
get_all_tasks(board_id='default') -> list[dict]
create_task(task_id, title, column, description='', board_id='default') -> dict
get_task(task_id) -> dict | None            # unchanged (task_id is globally unique)
move_task(task_id, new_column) -> dict      # unchanged
update_task(task_id, **kwargs) -> dict      # unchanged
delete_task(task_id) -> bool               # unchanged
```

### Migration / init
In `_init_database()`:
1. Create `boards` table if not exists
2. Add `board_id` columns to existing tables via `ALTER TABLE ... ADD COLUMN IF NOT EXISTS` (SQLite doesn't support IF NOT EXISTS on columns — check via `PRAGMA table_info`)
3. Create default board if no boards exist: `board_id='default'`, `name='General'`
4. Assign any existing `job_task_` tasks without `board_id` to `'default'`

---

## Task 2: Update `webui.py`

### New routes

```python
# Board management
GET  /api/boards                    -> list all boards
POST /api/boards                    -> create board (body: {board_id, name, description, columns})
GET  /api/boards/<board_id>         -> get board metadata
PUT  /api/boards/<board_id>         -> update board
DELETE /api/boards/<board_id>       -> delete board (must be empty or force=true)

# Board page
GET  /board/<board_id>              -> render kanban.html (pass board_id to template)
GET  /job-board                     -> redirect to /board/default  (backward compat)

# Scoped task routes (add board_id to existing routes)
GET  /api/boards/<board_id>/tasks           -> get tasks for board
POST /api/boards/<board_id>/tasks           -> create task in board
PUT  /api/boards/<board_id>/tasks/<key>/move -> move task
PUT  /api/boards/<board_id>/tasks/<key>     -> update task
DELETE /api/boards/<board_id>/tasks/<key>   -> delete task
POST /api/boards/<board_id>/tasks/sync      -> sync memories to board
```

Keep the old `/api/tasks` routes pointing at `board_id='default'` for backward compat.

### Board page route
```python
@app.route('/board/<board_id>')
def kanban_board(board_id):
    board = task_manager.get_board(board_id)
    if board is None:
        abort(404)
    return render_template('kanban.html', board=board)
```

---

## Task 3: Update `kanban.html`

Pass board context from Flask to JS:
```html
<script>
  const BOARD_ID = "{{ board.board_id }}";
  const BOARD_NAME = "{{ board.name }}";
  const BOARD_COLUMNS = {{ board.columns | tojson }};
</script>
```

Add board name to the header (replacing the hardcoded "Job Board" title).

Add a **board switcher** — a dropdown or sidebar showing all boards, linking to `/board/<board_id>`.

---

## Task 4: Update `kanban.js`

### API base path
All API calls switch from `/api/tasks` to `/api/boards/${BOARD_ID}/tasks`:
```js
const API_BASE = `/api/boards/${BOARD_ID}/tasks`;
```

### Dynamic columns
Replace hardcoded `COLUMNS` constant with `BOARD_COLUMNS` injected from template:
```js
const COLUMNS = BOARD_COLUMNS.map(col => ({
    id: col.id || col,
    name: col.name || col.charAt(0).toUpperCase() + col.slice(1),
    icon: col.icon || '📋'
}));
```

### Board switcher
Fetch `/api/boards` on load, render a board-switcher nav (top bar or sidebar) with links to each board.

---

## Task 5: Update `index.html` (Memory Manager)

Add a **Boards** link to the toolbar alongside the existing Kanban button:
```html
<a href="/board/default" class="btn btn-view">📋 Kanban</a>
```
→ becomes a dropdown listing all boards.

---

## Task 6: MCP tools for board-aware task management

Add to `server.py`:

```python
@mcp.tool()
async def list_boards() -> str:
    """List all Kanban boards."""

@mcp.tool()
async def create_board(board_id: str, name: str, description: str = "", columns: str = "") -> str:
    """Create a new Kanban board."""

@mcp.tool()
async def list_tasks(board_id: str = "default") -> str:
    """List all tasks on a board."""

@mcp.tool()
async def create_task(title: str, board_id: str = "default", column: str = "ready", description: str = "") -> str:
    """Create a task on a board."""

@mcp.tool()
async def move_task(task_id: str, column: str) -> str:
    """Move a task to a different column."""
```

---

## Task 7: Build & deploy

```bash
# Build new amd64 image
docker buildx use multiarch
docker buildx build --platform linux/amd64 \
    -t reg.coining.it/contextkeep-v2:0.2.0 \
    -t reg.coining.it/contextkeep-v2:latest \
    --push .

# Update K8s deployment
kubectl set image deployment/contextkeep-v2 -n contextkeep-test \
    contextkeep=reg.coining.it/contextkeep-v2:0.2.0

# Verify
kubectl rollout status deployment/contextkeep-v2 -n contextkeep-test
curl http://192.168.10.180:5001/api/boards
curl http://192.168.10.180:5001/board/default
```

---

## Task 8: Push to GitHub

```bash
git add -A
git commit -m "feat: multi-board Kanban support"
git push -u origin feature/multiboard
```

---

## Verification Criteria
- [ ] `GET /api/boards` returns at least the default board
- [ ] `POST /api/boards` creates a new board
- [ ] `/board/<board_id>` renders the correct board
- [ ] `/job-board` still works (redirects to `/board/default`)
- [ ] Tasks created on one board don't appear on another
- [ ] Board switcher visible in UI
- [ ] Existing memories/tasks on `default` board unaffected
- [ ] MCP tools `list_boards`, `create_board`, `list_tasks`, `create_task`, `move_task` working
- [ ] Image pushed to registry, pod healthy

## What NOT To Do
- Do NOT break the existing `/api/tasks` routes (keep as default-board aliases)
- Do NOT rename `job_task_` prefix — memory keys stay compatible
- Do NOT delete the `fabio` column from the default board (it exists, just keep it)
- Do NOT touch production at `192.168.10.186`
