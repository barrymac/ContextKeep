import sqlite3
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = DATA_DIR / "kanban.db"

DEFAULT_COLUMNS = [
    {"id": "blocked",     "name": "Blocked",     "icon": "🔴"},
    {"id": "ready",       "name": "Ready",        "icon": "📋"},
    {"id": "in_progress", "name": "In Progress",  "icon": "⚡"},
    {"id": "done",        "name": "Done",         "icon": "✅"},
    {"id": "archive",     "name": "Archive",      "icon": "📦"},
]

TAG_COLUMN_MAP = {
    'blocked': 'blocked', 'ready': 'ready',
    'in_progress': 'in_progress', 'wip': 'in_progress',
    'done': 'done', 'archive': 'archive',
    'fabio': 'fabio', 'fabio_queue': 'fabio',
}


class TaskManager:

    def __init__(self, db_path: str = None):
        self.db_path = db_path or str(DEFAULT_DB_PATH)
        self._memory_conn = None
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        if self.db_path == ":memory:":
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(":memory:")
                self._memory_conn.row_factory = sqlite3.Row
            return self._memory_conn
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_connection(self, conn: sqlite3.Connection):
        if self.db_path != ":memory:":
            conn.close()

    def _init_database(self):
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS boards (
                board_id   TEXT PRIMARY KEY,
                name       TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                columns    TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_columns (
                task_id  TEXT PRIMARY KEY,
                column   TEXT NOT NULL,
                position INTEGER NOT NULL DEFAULT 0,
                board_id TEXT NOT NULL DEFAULT 'default'
            )
        ''')

        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_metadata (
                task_id     TEXT PRIMARY KEY,
                title       TEXT,
                description TEXT,
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL,
                board_id    TEXT NOT NULL DEFAULT 'default',
                FOREIGN KEY (task_id) REFERENCES task_columns(task_id) ON DELETE CASCADE
            )
        ''')

        # Migrate: add board_id column if missing (SQLite lacks IF NOT EXISTS on columns)
        for table in ('task_columns', 'task_metadata'):
            cursor.execute(f'PRAGMA table_info({table})')
            cols = [row[1] for row in cursor.fetchall()]
            if 'board_id' not in cols:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN board_id TEXT NOT NULL DEFAULT 'default'")

        conn.commit()

        # Ensure default board exists
        cursor.execute('SELECT board_id FROM boards WHERE board_id = ?', ('default',))
        if cursor.fetchone() is None:
            now = datetime.now().astimezone().isoformat()
            cursor.execute(
                'INSERT INTO boards (board_id, name, description, columns, created_at, updated_at) VALUES (?,?,?,?,?,?)',
                ('default', 'General', 'Default board', json.dumps(DEFAULT_COLUMNS), now, now)
            )
            conn.commit()

        self._close_connection(conn)

    def create_board(self, board_id: str, name: str, description: str = '', columns: list = None) -> Dict:
        now = datetime.now().astimezone().isoformat()
        cols = columns or DEFAULT_COLUMNS
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO boards (board_id, name, description, columns, created_at, updated_at) VALUES (?,?,?,?,?,?)',
            (board_id, name, description, json.dumps(cols), now, now)
        )
        conn.commit()
        self._close_connection(conn)
        return self.get_board(board_id)

    def get_board(self, board_id: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM boards WHERE board_id = ?', (board_id,))
        row = cursor.fetchone()
        self._close_connection(conn)
        if row is None:
            return None
        d = dict(row)
        d['columns'] = json.loads(d['columns'])
        return d

    def list_boards(self) -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM boards ORDER BY created_at')
        rows = cursor.fetchall()
        self._close_connection(conn)
        result = []
        for row in rows:
            d = dict(row)
            d['columns'] = json.loads(d['columns'])
            result.append(d)
        return result

    def update_board(self, board_id: str, name: str = None, description: str = None, columns: list = None) -> Optional[Dict]:
        board = self.get_board(board_id)
        if board is None:
            return None
        now = datetime.now().astimezone().isoformat()
        new_name = name if name is not None else board['name']
        new_desc = description if description is not None else board['description']
        new_cols = json.dumps(columns if columns is not None else board['columns'])
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE boards SET name=?, description=?, columns=?, updated_at=? WHERE board_id=?',
            (new_name, new_desc, new_cols, now, board_id)
        )
        conn.commit()
        self._close_connection(conn)
        return self.get_board(board_id)

    def delete_board(self, board_id: str) -> bool:
        if board_id == 'default':
            return False
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM task_columns WHERE board_id = ?', (board_id,))
        cursor.execute('DELETE FROM task_metadata WHERE board_id = ?', (board_id,))
        cursor.execute('DELETE FROM boards WHERE board_id = ?', (board_id,))
        conn.commit()
        self._close_connection(conn)
        return True

    def _get_column_ids(self, board_id: str) -> List[str]:
        board = self.get_board(board_id)
        if board is None:
            return [c['id'] for c in DEFAULT_COLUMNS]
        return [c['id'] if isinstance(c, dict) else c for c in board['columns']]

    def _validate_column(self, column: str, board_id: str = 'default') -> str:
        valid = self._get_column_ids(board_id)
        return column if column in valid else (valid[1] if len(valid) > 1 else valid[0])

    def detect_column_from_tags(self, tags: List[str]) -> str:
        if not tags:
            return 'ready'
        normalized = [t.lower().lstrip('#') for t in tags]
        for col, mapped in TAG_COLUMN_MAP.items():
            if col in normalized:
                return mapped
        return 'ready'

    def _get_next_position(self, column: str, board_id: str = 'default') -> int:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'SELECT MAX(position) FROM task_columns WHERE column = ? AND board_id = ?',
            (column, board_id)
        )
        result = cursor.fetchone()[0]
        self._close_connection(conn)
        return (result + 1) if result is not None else 0

    def create_task(self, task_id: str, title: str, column: str = 'ready',
                    description: str = '', board_id: str = 'default') -> Dict:
        column = self._validate_column(column, board_id)
        position = self._get_next_position(column, board_id)
        now = datetime.now().astimezone().isoformat()
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO task_columns (task_id, column, position, board_id) VALUES (?,?,?,?)',
            (task_id, column, position, board_id)
        )
        cursor.execute(
            'INSERT INTO task_metadata (task_id, title, description, created_at, updated_at, board_id) VALUES (?,?,?,?,?,?)',
            (task_id, title, description, now, now, board_id)
        )
        conn.commit()
        self._close_connection(conn)
        return {'task_id': task_id, 'title': title, 'column': column,
                'position': position, 'description': description,
                'created_at': now, 'updated_at': now, 'board_id': board_id}

    def get_task(self, task_id: str) -> Optional[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tc.board_id,
                   tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            WHERE tc.task_id = ?
        ''', (task_id,))
        row = cursor.fetchone()
        self._close_connection(conn)
        return dict(row) if row else None

    def get_all_tasks(self, board_id: str = 'default') -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tc.board_id,
                   tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            WHERE tc.board_id = ?
            ORDER BY tc.column, tc.position
        ''', (board_id,))
        rows = cursor.fetchall()
        self._close_connection(conn)
        return [dict(row) for row in rows]

    def move_task(self, task_id: str, new_column: str) -> Optional[Dict]:
        task = self.get_task(task_id)
        if task is None:
            return None
        board_id = task.get('board_id', 'default')
        new_column = self._validate_column(new_column, board_id)
        new_position = self._get_next_position(new_column, board_id)
        now = datetime.now().astimezone().isoformat()
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('UPDATE task_columns SET column=?, position=? WHERE task_id=?',
                       (new_column, new_position, task_id))
        cursor.execute('UPDATE task_metadata SET updated_at=? WHERE task_id=?', (now, task_id))
        conn.commit()
        self._close_connection(conn)
        return self.get_task(task_id)

    def update_task(self, task_id: str, title: str = None, description: str = None) -> Optional[Dict]:
        task = self.get_task(task_id)
        if task is None:
            return None
        now = datetime.now().astimezone().isoformat()
        title = title if title is not None else task['title']
        description = description if description is not None else task['description']
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute(
            'UPDATE task_metadata SET title=?, description=?, updated_at=? WHERE task_id=?',
            (title, description, now, task_id)
        )
        conn.commit()
        self._close_connection(conn)
        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        if self.get_task(task_id) is None:
            return False
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM task_columns WHERE task_id=?', (task_id,))
        cursor.execute('DELETE FROM task_metadata WHERE task_id=?', (task_id,))
        conn.commit()
        self._close_connection(conn)
        return True

    def get_tasks_by_column(self, column: str, board_id: str = 'default') -> List[Dict]:
        conn = self._get_connection()
        cursor = conn.cursor()
        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tc.board_id,
                   tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            WHERE tc.column = ? AND tc.board_id = ?
            ORDER BY tc.position
        ''', (column, board_id))
        rows = cursor.fetchall()
        self._close_connection(conn)
        return [dict(row) for row in rows]


task_manager = TaskManager()
