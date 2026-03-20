"""Task Manager module for Kanban board functionality.

Manages task positions and metadata using SQLite database.
Tasks are stored as memories with 'job_task_' prefix.
"""

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# Configuration
PROJECT_ROOT = Path(__file__).parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DEFAULT_DB_PATH = DATA_DIR / "kanban.db"


class TaskManager:
    """Manages Kanban board tasks with SQLite persistence."""

    COLUMNS = ['blocked', 'fabio', 'ready', 'in_progress', 'done', 'archive']

    # Tag to column mapping
    TAG_COLUMN_MAP = {
        'blocked': 'blocked',
        'fabio': 'fabio',
        'fabio_queue': 'fabio',
        'ready': 'ready',
        'in_progress': 'in_progress',
        'wip': 'in_progress',
        'done': 'done',
        'archive': 'archive',
    }

    def __init__(self, db_path: str = None):
        """Initialize TaskManager with SQLite database.

        Args:
            db_path: Path to SQLite database file. Use ':memory:' for in-memory DB.
        """
        if db_path is None:
            db_path = str(DEFAULT_DB_PATH)

        self.db_path = db_path
        self._memory_conn = None  # Persistent connection for :memory: databases
        self._init_database()

    def _get_connection(self) -> sqlite3.Connection:
        """Get a database connection with Row factory.

        For in-memory databases, returns the same persistent connection.
        For file databases, creates a new connection each time.
        """
        if self.db_path == ":memory:":
            if self._memory_conn is None:
                self._memory_conn = sqlite3.connect(":memory:")
                self._memory_conn.row_factory = sqlite3.Row
            return self._memory_conn

        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _close_connection(self, conn: sqlite3.Connection):
        """Close database connection.

        For in-memory databases, does nothing (keeps connection alive).
        For file databases, closes the connection.
        """
        if self.db_path != ":memory:":
            conn.close()

    def _init_database(self):
        """Initialize database tables."""
        conn = self._get_connection()
        cursor = conn.cursor()

        # Create task_columns table for position tracking
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_columns (
                task_id TEXT PRIMARY KEY,
                column TEXT NOT NULL,
                position INTEGER NOT NULL DEFAULT 0
            )
        ''')

        # Create task_metadata table for additional task info
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS task_metadata (
                task_id TEXT PRIMARY KEY,
                title TEXT,
                description TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (task_id) REFERENCES task_columns(task_id) ON DELETE CASCADE
            )
        ''')

        conn.commit()
        self._close_connection(conn)

    def _validate_column(self, column: str) -> str:
        """Validate column name, default to 'ready' if invalid.

        Args:
            column: Column name to validate.

        Returns:
            Valid column name.
        """
        if column in self.COLUMNS:
            return column
        return 'ready'

    def detect_column_from_tags(self, tags: List[str]) -> str:
        """Detect the appropriate column from task tags.

        Args:
            tags: List of tags (e.g., ['#task', '#blocked', '#high'])

        Returns:
            Column name based on tags, defaults to 'ready' if no column tag found.
        """
        if not tags:
            return 'ready'

        # Normalize tags (remove #, lowercase)
        normalized_tags = [t.lower().lstrip('#') for t in tags]

        # Check for column-defining tags in priority order
        for column in ['blocked', 'done', 'archive', 'in_progress', 'fabio', 'ready']:
            if column in normalized_tags:
                return column
            # Check aliases
            if column == 'in_progress' and 'wip' in normalized_tags:
                return 'in_progress'
            if column == 'fabio' and 'fabio_queue' in normalized_tags:
                return 'fabio'

        return 'ready'

    def _get_next_position(self, column: str) -> int:
        """Get the next available position in a column.

        Args:
            column: Column name.

        Returns:
            Next position index.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            'SELECT MAX(position) FROM task_columns WHERE column = ?',
            (column,)
        )
        result = cursor.fetchone()[0]
        self._close_connection(conn)

        return (result + 1) if result is not None else 0

    def create_task(
        self,
        task_id: str,
        title: str,
        column: str = "ready",
        description: str = ""
    ) -> Dict[str, Any]:
        """Create a new task.

        Args:
            task_id: Unique task identifier.
            title: Task title.
            column: Initial column (defaults to 'ready').
            description: Optional task description.

        Returns:
            Created task data.
        """
        column = self._validate_column(column)
        position = self._get_next_position(column)
        now = datetime.now().astimezone().isoformat()

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            'INSERT INTO task_columns (task_id, column, position) VALUES (?, ?, ?)',
            (task_id, column, position)
        )

        cursor.execute(
            'INSERT INTO task_metadata (task_id, title, description, created_at, updated_at) VALUES (?, ?, ?, ?, ?)',
            (task_id, title, description, now, now)
        )

        conn.commit()
        self._close_connection(conn)

        return {
            'task_id': task_id,
            'title': title,
            'column': column,
            'position': position,
            'description': description,
            'created_at': now,
            'updated_at': now
        }

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Get a task by ID.

        Args:
            task_id: Task identifier.

        Returns:
            Task data or None if not found.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            WHERE tc.task_id = ?
        ''', (task_id,))

        row = cursor.fetchone()
        self._close_connection(conn)

        if row is None:
            return None

        return dict(row)

    def get_all_tasks(self) -> List[Dict[str, Any]]:
        """Get all tasks.

        Returns:
            List of all tasks.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            ORDER BY tc.column, tc.position
        ''')

        rows = cursor.fetchall()
        self._close_connection(conn)

        return [dict(row) for row in rows]

    def get_tasks_by_column(self, column: str) -> List[Dict[str, Any]]:
        """Get all tasks in a specific column.

        Args:
            column: Column name.

        Returns:
            List of tasks in the column, ordered by position.
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('''
            SELECT tc.task_id, tc.column, tc.position, tm.title, tm.description, tm.created_at, tm.updated_at
            FROM task_columns tc
            JOIN task_metadata tm ON tc.task_id = tm.task_id
            WHERE tc.column = ?
            ORDER BY tc.position
        ''', (column,))

        rows = cursor.fetchall()
        self._close_connection(conn)

        return [dict(row) for row in rows]

    def move_task(self, task_id: str, new_column: str) -> Optional[Dict[str, Any]]:
        """Move a task to a different column.

        Args:
            task_id: Task identifier.
            new_column: Target column name.

        Returns:
            Updated task data or None if task not found.
        """
        new_column = self._validate_column(new_column)

        # Check if task exists
        task = self.get_task(task_id)
        if task is None:
            return None

        new_position = self._get_next_position(new_column)
        now = datetime.now().astimezone().isoformat()

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            'UPDATE task_columns SET column = ?, position = ? WHERE task_id = ?',
            (new_column, new_position, task_id)
        )

        cursor.execute(
            'UPDATE task_metadata SET updated_at = ? WHERE task_id = ?',
            (now, task_id)
        )

        conn.commit()
        self._close_connection(conn)

        return self.get_task(task_id)

    def delete_task(self, task_id: str) -> bool:
        """Delete a task.

        Args:
            task_id: Task identifier.

        Returns:
            True if task was deleted, False if not found.
        """
        # Check if task exists
        task = self.get_task(task_id)
        if task is None:
            return False

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute('DELETE FROM task_columns WHERE task_id = ?', (task_id,))
        cursor.execute('DELETE FROM task_metadata WHERE task_id = ?', (task_id,))

        conn.commit()
        self._close_connection(conn)

        return True

    def update_task(
        self,
        task_id: str,
        title: str = None,
        description: str = None
    ) -> Optional[Dict[str, Any]]:
        """Update a task's metadata.

        Args:
            task_id: Task identifier.
            title: New title (optional).
            description: New description (optional).

        Returns:
            Updated task data or None if task not found.
        """
        # Check if task exists
        task = self.get_task(task_id)
        if task is None:
            return None

        now = datetime.now().astimezone().isoformat()

        # Use existing values if not provided
        if title is None:
            title = task['title']
        if description is None:
            description = task['description']

        conn = self._get_connection()
        cursor = conn.cursor()

        cursor.execute(
            'UPDATE task_metadata SET title = ?, description = ?, updated_at = ? WHERE task_id = ?',
            (title, description, now, task_id)
        )

        conn.commit()
        self._close_connection(conn)

        return self.get_task(task_id)


# Global instance
task_manager = TaskManager()