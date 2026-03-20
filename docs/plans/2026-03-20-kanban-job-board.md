# Kanban Job Board Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a Kanban-style task board to ContextKeep WebUI for managing multi-agent workflows.

**Architecture:** Tasks stored as memories with `job_task_` prefix. SQLite database for column ordering. Flask routes for board rendering and REST API. HTML5 drag-and-drop for card movement.

**Tech Stack:** Python/Flask, SQLite, HTML5 Drag & Drop, Vanilla JavaScript

---

## Task 1: Create SQLite Database and Task Manager Module

**Files:**
- Create: `core/task_manager.py`
- Create: `data/tasks.db` (auto-created by code)

**Step 1: Write the failing test**

Create `tests/test_task_manager.py`:

```python
import pytest
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.task_manager import TaskManager

def test_task_manager_creates_database():
    """Test that TaskManager initializes the database."""
    tm = TaskManager(':memory:')
    assert tm is not None

def test_create_task():
    """Test creating a task entry."""
    tm = TaskManager(':memory:')
    tm.create_task('job_task_T001', column='ready', position=0)
    result = tm.get_task('job_task_T001')
    assert result['column'] == 'ready'
    assert result['position'] == 0

def test_move_task():
    """Test moving a task to different column."""
    tm = TaskManager(':memory:')
    tm.create_task('job_task_T001', column='ready', position=0)
    tm.move_task('job_task_T001', 'in_progress', 0)
    result = tm.get_task('job_task_T001')
    assert result['column'] == 'in_progress'

def test_get_all_tasks():
    """Test retrieving all tasks."""
    tm = TaskManager(':memory:')
    tm.create_task('job_task_T001', column='ready', position=0)
    tm.create_task('job_task_T002', column='blocked', position=0)
    tasks = tm.get_all_tasks()
    assert len(tasks) == 2

def test_delete_task():
    """Test deleting a task."""
    tm = TaskManager(':memory:')
    tm.create_task('job_task_T001', column='ready', position=0)
    tm.delete_task('job_task_T001')
    result = tm.get_task('job_task_T001')
    assert result is None
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_task_manager.py -v`
Expected: FAIL - module not found

**Step 3: Create tests directory and test file**

```bash
mkdir -p tests
touch tests/__init__.py
touch tests/test_task_manager.py
```

**Step 4: Write minimal implementation**

Create `core/task_manager.py`:

```python
"""
Task Manager for Kanban Job Board
Manages task column positions and ordering via SQLite
"""

import sqlite3
from pathlib import Path
from typing import Optional, List, Dict, Any


class TaskManager:
    """Manages Kanban task positions in SQLite database."""

    COLUMNS = ['blocked', 'fabio', 'ready', 'in_progress', 'done', 'archive']

    def __init__(self, db_path: str = None):
        """Initialize TaskManager with database path."""
        if db_path is None:
            data_dir = Path(__file__).parent.parent / 'data'
            data_dir.mkdir(exist_ok=True)
            db_path = str(data_dir / 'tasks.db')

        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        """Initialize database schema."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_columns (
                task_key TEXT PRIMARY KEY,
                column_name TEXT NOT NULL DEFAULT 'ready',
                position INTEGER DEFAULT 0
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_metadata (
                task_key TEXT PRIMARY KEY,
                assignee TEXT,
                priority TEXT DEFAULT 'medium',
                due_date TEXT,
                FOREIGN KEY (task_key) REFERENCES task_columns(task_key)
            )
        ''')

        conn.commit()
        conn.close()

    def create_task(self, task_key: str, column: str = 'ready',
                    position: int = 0, assignee: str = None,
                    priority: str = 'medium') -> Dict[str, Any]:
        """Create a new task entry."""
        if column not in self.COLUMNS:
            column = 'ready'

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            'INSERT OR REPLACE INTO task_columns (task_key, column_name, position) VALUES (?, ?, ?)',
            (task_key, column, position)
        )

        cursor.execute(
            'INSERT OR REPLACE INTO task_metadata (task_key, assignee, priority) VALUES (?, ?, ?)',
            (task_key, assignee, priority)
        )

        conn.commit()
        conn.close()

        return self.get_task(task_key)

    def get_task(self, task_key: str) -> Optional[Dict[str, Any]]:
        """Get task by key."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_key, tc.column_name, tc.position,
                   tm.assignee, tm.priority, tm.due_date
            FROM task_columns tc
            LEFT JOIN task_metadata tm ON tc.task_key = tm.task_key
            WHERE tc.task_key = ?
        ''', (task_key,))

        row = cursor.fetchone()
        conn.close()

        if row is None:
            return None

        return dict(row)

    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """Get all tasks."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_key, tc.column_name, tc.position,
                   tm.assignee, tm.priority, tm.due_date
            FROM task_columns tc
            LEFT JOIN task_metadata tm ON tc.task_key = tm.task_key
            ORDER BY tc.column_name, tc.position
        ''')

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]

    def move_task(self, task_key: str, column: str, position: int) -> Optional[Dict[str, Any]]:
        """Move task to a different column."""
        if column not in self.COLUMNS:
            return None

        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute(
            'UPDATE task_columns SET column_name = ?, position = ? WHERE task_key = ?',
            (column, position, task_key)
        )

        conn.commit()
        conn.close()

        return self.get_task(task_key)

    def delete_task(self, task_key: str) -> bool:
        """Delete a task."""
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()

        cursor.execute('DELETE FROM task_columns WHERE task_key = ?', (task_key,))
        cursor.execute('DELETE FROM task_metadata WHERE task_key = ?', (task_key,))

        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()

        return deleted

    def get_tasks_by_column(self, column: str) -> List[Dict[str, Any]]:
        """Get all tasks in a specific column."""
        if column not in self.COLUMNS:
            return []

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_key, tc.column_name, tc.position,
                   tm.assignee, tm.priority, tm.due_date
            FROM task_columns tc
            LEFT JOIN task_metadata tm ON tc.task_key = tm.task_key
            WHERE tc.column_name = ?
            ORDER BY tc.position
        ''', (column,))

        rows = cursor.fetchall()
        conn.close()

        return [dict(row) for row in rows]


# Global instance
task_manager = TaskManager()
```

**Step 5: Run test to verify it passes**

Run: `pytest tests/test_task_manager.py -v`
Expected: PASS (6 tests)

**Step 6: Commit**

```bash
git add core/task_manager.py tests/
git commit -m "feat: add TaskManager module for Kanban board"
```

---

## Task 2: Add Task API Endpoints to WebUI

**Files:**
- Modify: `webui.py`

**Step 1: Write the failing test**

Create `tests/test_task_api.py`:

```python
import pytest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from webui import app
import json

@pytest.fixture
def client():
    app.config['TESTING'] = True
    with app.test_client() as client:
        yield client

def test_get_tasks_empty(client):
    """Test GET /api/tasks returns empty list initially."""
    response = client.get('/api/tasks')
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] == True
    assert isinstance(data['tasks'], list)

def test_create_task(client):
    """Test POST /api/tasks creates a task."""
    response = client.post('/api/tasks', json={
        'key': 'job_task_TEST001',
        'title': 'Test Task',
        'content': 'Test content',
        'column': 'ready',
        'assignee': 'fabio',
        'priority': 'high'
    })
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] == True

def test_move_task(client):
    """Test PUT /api/tasks/<key>/move moves task."""
    # Create task first
    client.post('/api/tasks', json={
        'key': 'job_task_TEST002',
        'title': 'Move Test',
        'content': 'Test',
        'column': 'ready'
    })
    # Move it
    response = client.put('/api/tasks/job_task_TEST002/move', json={
        'column': 'in_progress',
        'position': 0
    })
    assert response.status_code == 200
    data = json.loads(response.data)
    assert data['success'] == True
```

**Step 2: Run test to verify it fails**

Run: `pytest tests/test_task_api.py -v`
Expected: FAIL - 404 on /api/tasks

**Step 3: Add task endpoints to webui.py**

Add to `webui.py` after existing routes:

```python
# === Task/Kanban API Routes ===
from core.task_manager import task_manager

@app.route('/job-board')
def kanban_board():
    """Render the Kanban board page."""
    return render_template('kanban.html')

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """Get all tasks with memory content merged."""
    try:
        from core.memory_manager import memory_manager

        # Get all task entries from SQLite
        task_entries = task_manager.get_all_tasks()

        # Merge with memory content
        tasks = []
        for entry in task_entries:
            memory = memory_manager.retrieve_memory(entry['task_key'])
            if memory:
                tasks.append({
                    **entry,
                    'title': memory.get('title', ''),
                    'content': memory.get('content', ''),
                    'tags': memory.get('tags', []),
                    'updated_at': memory.get('updated_at', '')
                })
            else:
                # Task exists in SQLite but no memory - still show it
                tasks.append({
                    **entry,
                    'title': entry['task_key'],
                    'content': '',
                    'tags': [],
                    'updated_at': '',
                    'orphan': True
                })

        return jsonify({'success': True, 'tasks': tasks})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks', methods=['POST'])
def create_task():
    """Create a new task (memory + SQLite entry)."""
    try:
        from core.memory_manager import memory_manager

        data = request.json
        key = data.get('key', '')

        if not key:
            return jsonify({'success': False, 'error': 'Key is required'}), 400

        # Ensure key has job_task_ prefix
        if not key.startswith('job_task_'):
            key = f'job_task_{key}'

        # Create memory
        title = data.get('title', '')
        content = data.get('content', '')
        tags = data.get('tags', ['#task'])
        memory_manager.store_memory(key, content, tags, title)

        # Create SQLite entry
        task_manager.create_task(
            task_key=key,
            column=data.get('column', 'ready'),
            position=data.get('position', 0),
            assignee=data.get('assignee'),
            priority=data.get('priority', 'medium')
        )

        return jsonify({'success': True, 'task_key': key})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>/move', methods=['PUT'])
def move_task(key):
    """Move a task to a different column."""
    try:
        data = request.json
        column = data.get('column', 'ready')
        position = data.get('position', 0)

        result = task_manager.move_task(key, column, position)

        if result:
            return jsonify({'success': True, 'task': result})
        return jsonify({'success': False, 'error': 'Task not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['PUT'])
def update_task(key):
    """Update task content."""
    try:
        from core.memory_manager import memory_manager

        data = request.json

        # Update memory
        memory_manager.store_memory(
            key,
            data.get('content', ''),
            data.get('tags', []),
            data.get('title', '')
        )

        # Update SQLite metadata if provided
        if 'assignee' in data or 'priority' in data:
            task_manager.create_task(
                task_key=key,
                column=data.get('column', 'ready'),
                position=data.get('position', 0),
                assignee=data.get('assignee'),
                priority=data.get('priority')
            )

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['DELETE'])
def delete_task(key):
    """Delete a task (memory + SQLite entry)."""
    try:
        from core.memory_manager import memory_manager

        # Delete from both
        memory_manager.delete_memory(key)
        task_manager.delete_task(key)

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/sync', methods=['POST'])
def sync_tasks():
    """Sync task memories to SQLite index."""
    try:
        from core.memory_manager import memory_manager

        memories = memory_manager.list_memories()

        synced = 0
        for mem in memories:
            key = mem.get('key', '')
            if key.startswith('job_task_'):
                # Check if exists in SQLite
                existing = task_manager.get_task(key)
                if not existing:
                    # Create entry with defaults
                    tags = mem.get('tags', [])
                    priority = 'medium'
                    if '#high' in tags:
                        priority = 'high'
                    elif '#low' in tags:
                        priority = 'low'

                    task_manager.create_task(
                        task_key=key,
                        column='ready',
                        priority=priority
                    )
                    synced += 1

        return jsonify({'success': True, 'synced': synced})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500
```

**Step 4: Run test to verify it passes**

Run: `pytest tests/test_task_api.py -v`
Expected: PASS (3 tests)

**Step 5: Commit**

```bash
git add webui.py tests/test_task_api.py
git commit -m "feat: add Kanban task API endpoints"
```

---

## Task 3: Create Kanban Board HTML Template

**Files:**
- Create: `templates/kanban.html`

**Step 1: Create the Kanban template**

Create `templates/kanban.html`:

```html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Job Board - ContextKeep</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/static/css/style.css">
</head>
<body>
    <div class="app-container">
        <header>
            <div class="header-inner">
                <div class="logo-block">
                    <span class="logo-icon">🧠</span>
                    <div>
                        <h1>ContextKeep</h1>
                        <p class="subtitle">Job Board <span class="version-badge">Kanban</span></p>
                    </div>
                </div>
                <div class="header-stats">
                    <div class="stat-chip">
                        <span class="stat-label">Tasks</span>
                        <span class="stat-value" id="taskCount">—</span>
                    </div>
                </div>
            </div>
        </header>

        <main class="kanban-main">
            <div class="kanban-toolbar">
                <div class="search-bar">
                    <span class="search-icon">⌕</span>
                    <input type="text" id="searchTasks" placeholder="Search tasks..." />
                </div>
                <div class="kanban-actions">
                    <button id="syncBtn" class="btn btn-secondary">↻ Sync</button>
                    <button id="newTaskBtn" class="btn btn-primary">+ New Task</button>
                    <a href="/" class="btn btn-secondary">← Memories</a>
                </div>
            </div>

            <div id="kanbanBoard" class="kanban-board">
                <!-- Columns rendered by JS -->
            </div>
        </main>
    </div>

    <!-- New Task Modal -->
    <div id="newTaskModal" class="modal">
        <div class="modal-content">
            <span class="close">&times;</span>
            <h2>Create New Task</h2>
            <label class="field-label">Task ID</label>
            <input type="text" id="newTaskKey" class="edit-title" placeholder="T-001 (auto-prefixed with job_task_)" />
            <label class="field-label">Title</label>
            <input type="text" id="newTaskTitle" class="edit-title" placeholder="Task title" />
            <label class="field-label">Content</label>
            <textarea id="newTaskContent" class="edit-content" placeholder="Task details..."></textarea>
            <div class="form-row">
                <div>
                    <label class="field-label">Column</label>
                    <select id="newTaskColumn" class="edit-title">
                        <option value="ready">📋 Ready</option>
                        <option value="blocked">🔴 Blocked</option>
                        <option value="fabio">👤 Fabio's Queue</option>
                        <option value="in_progress">⚡ In Progress</option>
                    </select>
                </div>
                <div>
                    <label class="field-label">Priority</label>
                    <select id="newTaskPriority" class="edit-title">
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="low">Low</option>
                    </select>
                </div>
                <div>
                    <label class="field-label">Assignee</label>
                    <select id="newTaskAssignee" class="edit-title">
                        <option value="">Unassigned</option>
                        <option value="fabio">👤 Fabio</option>
                        <option value="steve">🤖 Steve</option>
                        <option value="scout">🤖 Scout</option>
                        <option value="claude_code">🤖 Claude Code</option>
                    </select>
                </div>
            </div>
            <div class="modal-actions">
                <button id="createTaskBtn" class="btn btn-primary">Create Task</button>
                <button class="btn btn-secondary close">Cancel</button>
            </div>
        </div>
    </div>

    <!-- Edit Task Modal -->
    <div id="editTaskModal" class="modal">
        <div class="modal-content">
            <span class="close">&times;</span>
            <h2>Edit Task</h2>
            <input type="hidden" id="editTaskKey" />
            <label class="field-label">Title</label>
            <input type="text" id="editTaskTitle" class="edit-title" />
            <label class="field-label">Content</label>
            <textarea id="editTaskContent" class="edit-content"></textarea>
            <div class="form-row">
                <div>
                    <label class="field-label">Priority</label>
                    <select id="editTaskPriority" class="edit-title">
                        <option value="medium">Medium</option>
                        <option value="high">High</option>
                        <option value="low">Low</option>
                    </select>
                </div>
                <div>
                    <label class="field-label">Assignee</label>
                    <select id="editTaskAssignee" class="edit-title">
                        <option value="">Unassigned</option>
                        <option value="fabio">👤 Fabio</option>
                        <option value="steve">🤖 Steve</option>
                        <option value="scout">🤖 Scout</option>
                        <option value="claude_code">🤖 Claude Code</option>
                    </select>
                </div>
            </div>
            <div class="modal-actions">
                <button id="saveTaskBtn" class="btn btn-primary">Save</button>
                <button class="btn btn-secondary close">Cancel</button>
            </div>
        </div>
    </div>

    <script src="/static/js/kanban.js"></script>
</body>
</html>
```

**Step 2: Commit**

```bash
git add templates/kanban.html
git commit -m "feat: add Kanban board HTML template"
```

---

## Task 4: Create Kanban JavaScript Module

**Files:**
- Create: `static/js/kanban.js`

**Step 1: Create the Kanban JavaScript**

Create `static/js/kanban.js`:

```javascript
/**
 * Kanban Board - Task Management UI
 */

const COLUMNS = [
    { id: 'blocked', name: 'Blocked', icon: '🔴' },
    { id: 'fabio', name: "Fabio's Queue", icon: '👤' },
    { id: 'ready', name: 'Ready', icon: '📋' },
    { id: 'in_progress', name: 'In Progress', icon: '⚡' },
    { id: 'done', name: 'Done', icon: '✅' },
    { id: 'archive', name: 'Archive', icon: '📦' }
];

const COLUMN_ORDER = {
    'blocked': 'fabio',
    'fabio': 'ready',
    'ready': 'in_progress',
    'in_progress': 'done',
    'done': 'archive',
    'archive': null
};

const ASSIGNEE_COLORS = {
    'fabio': { bg: 'rgba(251, 191, 36, 0.15)', border: 'rgba(251, 191, 36, 0.4)', text: '#fbbf24' },
    'steve': { bg: 'rgba(124, 58, 237, 0.15)', border: 'rgba(124, 58, 237, 0.4)', text: '#a78bfa' },
    'scout': { bg: 'rgba(0, 212, 255, 0.15)', border: 'rgba(0, 212, 255, 0.4)', text: '#00d4ff' },
    'claude_code': { bg: 'rgba(59, 130, 246, 0.15)', border: 'rgba(59, 130, 246, 0.4)', text: '#3b82f6' }
};

const PRIORITY_COLORS = {
    'high': { bg: 'rgba(239, 68, 68, 0.15)', text: '#ef4444' },
    'medium': { bg: 'rgba(251, 191, 36, 0.15)', text: '#fbbf24' },
    'low': { bg: 'rgba(34, 197, 94, 0.15)', text: '#22c55e' }
};

let allTasks = [];
let draggedTask = null;

// === Initialize ===
document.addEventListener('DOMContentLoaded', () => {
    loadTasks();
    setupEventListeners();
});

// === API Calls ===
async function loadTasks() {
    try {
        const response = await fetch('/api/tasks');
        const data = await response.json();
        if (data.success) {
            allTasks = data.tasks;
            renderBoard();
            updateTaskCount();
        }
    } catch (error) {
        console.error('Failed to load tasks:', error);
    }
}

async function createTask(taskData) {
    try {
        const response = await fetch('/api/tasks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(taskData)
        });
        const data = await response.json();
        if (data.success) {
            loadTasks();
            closeModal('newTaskModal');
            return true;
        }
        alert('Error: ' + data.error);
    } catch (error) {
        console.error('Failed to create task:', error);
    }
    return false;
}

async function moveTask(taskKey, column, position) {
    try {
        const response = await fetch(`/api/tasks/${taskKey}/move`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ column, position })
        });
        return await response.json();
    } catch (error) {
        console.error('Failed to move task:', error);
    }
}

async function deleteTask(taskKey) {
    if (!confirm('Delete this task?')) return;
    try {
        const response = await fetch(`/api/tasks/${taskKey}`, { method: 'DELETE' });
        const data = await response.json();
        if (data.success) {
            loadTasks();
        }
    } catch (error) {
        console.error('Failed to delete task:', error);
    }
}

async function syncTasks() {
    try {
        const response = await fetch('/api/tasks/sync', { method: 'POST' });
        const data = await response.json();
        if (data.success) {
            loadTasks();
            alert(`Synced ${data.synced} new tasks`);
        }
    } catch (error) {
        console.error('Failed to sync:', error);
    }
}

// === Rendering ===
function renderBoard() {
    const board = document.getElementById('kanbanBoard');
    board.innerHTML = '';

    COLUMNS.forEach(col => {
        const columnEl = createColumn(col);
        board.appendChild(columnEl);
    });
}

function createColumn(col) {
    const tasks = allTasks.filter(t => t.column === col.id);

    const columnEl = document.createElement('div');
    columnEl.className = 'kanban-column';
    columnEl.dataset.column = col.id;

    columnEl.innerHTML = `
        <div class="column-header">
            <span class="column-icon">${col.icon}</span>
            <span class="column-title">${col.name}</span>
            <span class="column-count">${tasks.length}</span>
        </div>
        <div class="column-body" data-column="${col.id}">
            ${tasks.map(t => createTaskCard(t)).join('')}
        </div>
    `;

    // Setup drop zone
    const body = columnEl.querySelector('.column-body');
    body.addEventListener('dragover', handleDragOver);
    body.addEventListener('drop', handleDrop);
    body.addEventListener('dragleave', handleDragLeave);

    return columnEl;
}

function createTaskCard(task) {
    const priorityColor = PRIORITY_COLORS[task.priority] || PRIORITY_COLORS.medium;
    const assigneeColor = ASSIGNEE_COLORS[task.assignee] || {};

    const assigneeBadge = task.assignee ? `
        <span class="task-assignee" style="background:${assigneeColor.bg || 'var(--bg-hover)'}; border-color:${assigneeColor.border || 'var(--border)'}; color:${assigneeColor.text || 'var(--text-mid)'}">
            ${task.assignee === 'fabio' ? '👤' : '🤖'} ${task.assignee}
        </span>
    ` : '';

    return `
        <div class="task-card" draggable="true" data-task-key="${task.task_key}">
            <div class="task-header">
                <span class="task-id">${task.task_key.replace('job_task_', '')}</span>
                <span class="task-priority" style="background:${priorityColor.bg}; color:${priorityColor.text}">
                    ${task.priority.toUpperCase()}
                </span>
            </div>
            <div class="task-title">${escapeHtml(task.title || 'Untitled')}</div>
            ${assigneeBadge}
            <div class="task-actions">
                <button class="task-btn" onclick="moveToNext('${task.task_key}', '${task.column}')" title="Move to next column">→</button>
                <button class="task-btn" onclick="openEditModal('${task.task_key}')" title="Edit">✎</button>
                <button class="task-btn task-btn-danger" onclick="deleteTask('${task.task_key}')" title="Delete">🗑</button>
            </div>
        </div>
    `;
}

// === Drag & Drop ===
function handleDragStart(e) {
    draggedTask = e.target.dataset.taskKey;
    e.target.style.opacity = '0.5';
}

function handleDragEnd(e) {
    e.target.style.opacity = '1';
    draggedTask = null;
}

function handleDragOver(e) {
    e.preventDefault();
    e.currentTarget.classList.add('drop-target');
}

function handleDragLeave(e) {
    e.currentTarget.classList.remove('drop-target');
}

function handleDrop(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('drop-target');

    if (!draggedTask) return;

    const column = e.currentTarget.dataset.column;
    moveTask(draggedTask, column, 0).then(() => loadTasks());
}

// === Quick Actions ===
function moveToNext(taskKey, currentColumn) {
    const nextColumn = COLUMN_ORDER[currentColumn];
    if (nextColumn) {
        moveTask(taskKey, nextColumn, 0).then(() => loadTasks());
    }
}

// === Modals ===
function openEditModal(taskKey) {
    const task = allTasks.find(t => t.task_key === taskKey);
    if (!task) return;

    document.getElementById('editTaskKey').value = task.task_key;
    document.getElementById('editTaskTitle').value = task.title || '';
    document.getElementById('editTaskContent').value = task.content || '';
    document.getElementById('editTaskPriority').value = task.priority || 'medium';
    document.getElementById('editTaskAssignee').value = task.assignee || '';

    document.getElementById('editTaskModal').style.display = 'block';
}

function closeModal(modalId) {
    document.getElementById(modalId).style.display = 'none';
}

// === Event Listeners ===
function setupEventListeners() {
    // New task button
    document.getElementById('newTaskBtn').addEventListener('click', () => {
        document.getElementById('newTaskModal').style.display = 'block';
    });

    // Create task
    document.getElementById('createTaskBtn').addEventListener('click', () => {
        const key = document.getElementById('newTaskKey').value.trim();
        if (!key) {
            alert('Task ID is required');
            return;
        }

        createTask({
            key: key.startsWith('job_task_') ? key : `job_task_${key}`,
            title: document.getElementById('newTaskTitle').value,
            content: document.getElementById('newTaskContent').value,
            column: document.getElementById('newTaskColumn').value,
            priority: document.getElementById('newTaskPriority').value,
            assignee: document.getElementById('newTaskAssignee').value
        });
    });

    // Save task edit
    document.getElementById('saveTaskBtn').addEventListener('click', async () => {
        const key = document.getElementById('editTaskKey').value;
        const task = allTasks.find(t => t.task_key === key);

        await fetch(`/api/tasks/${key}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                title: document.getElementById('editTaskTitle').value,
                content: document.getElementById('editTaskContent').value,
                priority: document.getElementById('editTaskPriority').value,
                assignee: document.getElementById('editTaskAssignee').value,
                column: task?.column || 'ready',
                position: task?.position || 0
            })
        });

        closeModal('editTaskModal');
        loadTasks();
    });

    // Sync button
    document.getElementById('syncBtn').addEventListener('click', syncTasks);

    // Search
    document.getElementById('searchTasks').addEventListener('input', (e) => {
        const query = e.target.value.toLowerCase();
        document.querySelectorAll('.task-card').forEach(card => {
            const title = card.querySelector('.task-title').textContent.toLowerCase();
            card.style.display = title.includes(query) ? '' : 'none';
        });
    });

    // Modal close buttons
    document.querySelectorAll('.modal .close').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.target.closest('.modal').style.display = 'none';
        });
    });

    // Click outside modal to close
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) {
            e.target.style.display = 'none';
        }
    });

    // Global drag events
    document.addEventListener('dragstart', handleDragStart);
    document.addEventListener('dragend', handleDragEnd);
}

// === Utilities ===
function updateTaskCount() {
    document.getElementById('taskCount').textContent = allTasks.length;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
```

**Step 2: Commit**

```bash
git add static/js/kanban.js
git commit -m "feat: add Kanban board JavaScript module"
```

---

## Task 5: Add Kanban CSS Styles

**Files:**
- Modify: `static/css/style.css`

**Step 1: Add Kanban styles to style.css**

Append to `static/css/style.css`:

```css
/* ─── Kanban Board Styles ─── */
.kanban-main {
    grid-column: 1 / -1;
    padding: 1.5rem 2rem;
    overflow-y: auto;
}

.kanban-toolbar {
    display: flex;
    gap: 1rem;
    margin-bottom: 1.5rem;
    align-items: center;
}

.kanban-actions {
    display: flex;
    gap: 0.5rem;
    margin-left: auto;
}

.kanban-board {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 1rem;
    min-height: calc(100vh - 200px);
}

@media (max-width: 1400px) {
    .kanban-board {
        grid-template-columns: repeat(3, 1fr);
    }
}

@media (max-width: 900px) {
    .kanban-board {
        grid-template-columns: 1fr;
    }
}

.kanban-column {
    background: var(--bg-surface);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    display: flex;
    flex-direction: column;
    min-height: 400px;
}

.column-header {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    padding: 1rem;
    border-bottom: 1px solid var(--border);
    background: var(--bg-raised);
    border-radius: var(--radius-lg) var(--radius-lg) 0 0;
}

.column-icon {
    font-size: 1.2rem;
}

.column-title {
    font-weight: 600;
    color: var(--text);
    flex: 1;
}

.column-count {
    font-family: var(--font-mono);
    font-size: 0.75rem;
    color: var(--text-dim);
    background: var(--bg);
    padding: 2px 8px;
    border-radius: 12px;
}

.column-body {
    flex: 1;
    padding: 0.75rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    overflow-y: auto;
    transition: background 0.2s;
}

.column-body.drop-target {
    background: var(--cyan-dim);
}

/* ─── Task Cards ─── */
.task-card {
    background: var(--bg-raised);
    border: 1px solid var(--border);
    border-radius: var(--radius-md);
    padding: 0.85rem;
    cursor: grab;
    transition: var(--transition);
}

.task-card:hover {
    border-color: var(--cyan);
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.3);
}

.task-card:active {
    cursor: grabbing;
}

.task-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 0.5rem;
}

.task-id {
    font-family: var(--font-mono);
    font-size: 0.72rem;
    color: var(--cyan);
    opacity: 0.8;
}

.task-priority {
    font-size: 0.65rem;
    font-weight: 600;
    padding: 2px 6px;
    border-radius: 4px;
}

.task-title {
    font-size: 0.9rem;
    color: var(--text);
    margin-bottom: 0.5rem;
    line-height: 1.4;
    word-break: break-word;
}

.task-assignee {
    display: inline-block;
    font-size: 0.7rem;
    padding: 2px 8px;
    border-radius: 12px;
    border: 1px solid;
    margin-bottom: 0.5rem;
}

.task-actions {
    display: flex;
    gap: 0.35rem;
    margin-top: 0.5rem;
    padding-top: 0.5rem;
    border-top: 1px solid var(--border);
}

.task-btn {
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 4px;
    padding: 0.3rem 0.6rem;
    font-size: 0.8rem;
    cursor: pointer;
    color: var(--text-mid);
    transition: var(--transition);
}

.task-btn:hover {
    background: var(--bg-hover);
    color: var(--text);
    border-color: var(--border-bright);
}

.task-btn-danger:hover {
    background: rgba(239, 68, 68, 0.2);
    border-color: rgba(239, 68, 68, 0.4);
    color: #ef4444;
}

/* ─── Form Row ─── */
.form-row {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 1rem;
    margin-bottom: 1rem;
}

@media (max-width: 600px) {
    .form-row {
        grid-template-columns: 1fr;
    }
}

.form-row select {
    width: 100%;
}
```

**Step 2: Commit**

```bash
git add static/css/style.css
git commit -m "feat: add Kanban board CSS styles"
```

---

## Task 6: Add Kanban Button to Main UI

**Files:**
- Modify: `templates/index.html`

**Step 1: Add Kanban button to toolbar**

Find the view controls div (around line 72-76) and add the Kanban button:

```html
<div class="view-controls">
    <button id="gridViewBtn" class="btn btn-view active" title="Grid View">⊞ Grid</button>
    <button id="listViewBtn" class="btn btn-view" title="List View">☰ List</button>
    <button id="calendarViewBtn" class="btn btn-view" title="Calendar View">📅 Calendar</button>
    <a href="/job-board" class="btn btn-view" title="Kanban Board">📋 Kanban</a>
    <button id="newMemoryBtn" class="btn btn-primary">+ New Memory</button>
</div>
```

**Step 2: Commit**

```bash
git add templates/index.html
git commit -m "feat: add Kanban navigation button to main UI"
```

---

## Task 7: Integration Test and Final Commit

**Step 1: Run all tests**

Run: `pytest tests/ -v`
Expected: All tests pass

**Step 2: Start WebUI and verify manually**

Run: `python webui.py`
Open: http://localhost:5000/job-board
Verify:
- Board renders with 6 columns
- Can create new task
- Can drag cards between columns
- Quick actions work (move, edit, delete)

**Step 3: Final commit**

```bash
git add -A
git commit -m "feat: complete Kanban Job Board implementation"
```

---

## Summary

**Files Created:**
- `core/task_manager.py` - SQLite task management
- `templates/kanban.html` - Board template
- `static/js/kanban.js` - Frontend logic
- `tests/test_task_manager.py` - Unit tests
- `tests/test_task_api.py` - API tests

**Files Modified:**
- `webui.py` - Added task API endpoints
- `static/css/style.css` - Added Kanban styles
- `templates/index.html` - Added Kanban nav button

**Estimated Time:** 2-3 hours

---

*Plan created: 2026-03-20*