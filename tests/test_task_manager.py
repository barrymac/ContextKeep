"""Tests for TaskManager module."""

import pytest
import tempfile
import os
from pathlib import Path

from core.task_manager import TaskManager


class TestTaskManager:
    """Test suite for TaskManager class."""

    @pytest.fixture
    def task_manager(self):
        """Create a TaskManager with in-memory database for testing."""
        return TaskManager(db_path=":memory:")

    def test_task_manager_creates_database(self, task_manager):
        """Test that TaskManager creates the database tables on initialization."""
        # Check that tables exist by querying them
        import sqlite3
        conn = sqlite3.connect(":memory:")
        cursor = conn.cursor()

        # Tables should exist in the task_manager's database
        # We can verify by getting all tasks (should not raise)
        tasks = task_manager.get_all_tasks()
        assert tasks is not None
        assert isinstance(tasks, list)

    def test_create_task(self, task_manager):
        """Test creating a new task."""
        task = task_manager.create_task(
            task_id="job_task_001",
            title="Test Task",
            column="ready",
            description="A test task"
        )

        assert task is not None
        assert task["task_id"] == "job_task_001"
        assert task["title"] == "Test Task"
        assert task["column"] == "ready"
        assert task["position"] == 0  # First task in column
        assert "created_at" in task
        assert "updated_at" in task

    def test_move_task(self, task_manager):
        """Test moving a task between columns."""
        # Create a task in 'ready' column
        task = task_manager.create_task(
            task_id="job_task_002",
            title="Move Test Task",
            column="ready"
        )

        # Move to 'in_progress'
        updated_task = task_manager.move_task("job_task_002", "in_progress")

        assert updated_task is not None
        assert updated_task["column"] == "in_progress"

        # Verify the move persisted
        retrieved = task_manager.get_task("job_task_002")
        assert retrieved["column"] == "in_progress"

    def test_get_all_tasks(self, task_manager):
        """Test retrieving all tasks."""
        # Create multiple tasks
        task_manager.create_task(task_id="job_task_003", title="Task 3", column="ready")
        task_manager.create_task(task_id="job_task_004", title="Task 4", column="blocked")
        task_manager.create_task(task_id="job_task_005", title="Task 5", column="done")

        all_tasks = task_manager.get_all_tasks()

        assert len(all_tasks) == 3
        task_ids = [t["task_id"] for t in all_tasks]
        assert "job_task_003" in task_ids
        assert "job_task_004" in task_ids
        assert "job_task_005" in task_ids

    def test_delete_task(self, task_manager):
        """Test deleting a task."""
        # Create a task
        task_manager.create_task(
            task_id="job_task_006",
            title="Delete Test Task",
            column="ready"
        )

        # Verify it exists
        task = task_manager.get_task("job_task_006")
        assert task is not None

        # Delete it
        result = task_manager.delete_task("job_task_006")
        assert result is True

        # Verify it's gone
        task = task_manager.get_task("job_task_006")
        assert task is None

    def test_get_tasks_by_column(self, task_manager):
        """Test retrieving tasks by column."""
        # Create tasks in different columns
        task_manager.create_task(task_id="job_task_007", title="Task 7", column="blocked")
        task_manager.create_task(task_id="job_task_008", title="Task 8", column="blocked")
        task_manager.create_task(task_id="job_task_009", title="Task 9", column="ready")

        blocked_tasks = task_manager.get_tasks_by_column("blocked")
        ready_tasks = task_manager.get_tasks_by_column("ready")

        assert len(blocked_tasks) == 2
        assert len(ready_tasks) == 1

    def test_invalid_column_defaults_to_ready(self, task_manager):
        """Test that invalid column defaults to 'ready'."""
        task = task_manager.create_task(
            task_id="job_task_010",
            title="Invalid Column Task",
            column="nonexistent_column"
        )

        assert task["column"] == "ready"

    def test_get_nonexistent_task_returns_none(self, task_manager):
        """Test that getting a nonexistent task returns None."""
        task = task_manager.get_task("nonexistent_task")
        assert task is None

    def test_move_nonexistent_task_returns_none(self, task_manager):
        """Test that moving a nonexistent task returns None."""
        result = task_manager.move_task("nonexistent_task", "done")
        assert result is None

    def test_delete_nonexistent_task_returns_false(self, task_manager):
        """Test that deleting a nonexistent task returns False."""
        result = task_manager.delete_task("nonexistent_task")
        assert result is False

    def test_task_position_ordering(self, task_manager):
        """Test that tasks are ordered by position within columns."""
        # Create multiple tasks in the same column
        task1 = task_manager.create_task(task_id="job_task_011", title="Task 11", column="ready")
        task2 = task_manager.create_task(task_id="job_task_012", title="Task 12", column="ready")
        task3 = task_manager.create_task(task_id="job_task_013", title="Task 13", column="ready")

        assert task1["position"] == 0
        assert task2["position"] == 1
        assert task3["position"] == 2

    def test_columns_constant(self, task_manager):
        """Test that COLUMNS constant is properly defined."""
        assert hasattr(TaskManager, 'COLUMNS')
        assert 'blocked' in TaskManager.COLUMNS
        assert 'fabio' in TaskManager.COLUMNS
        assert 'ready' in TaskManager.COLUMNS
        assert 'in_progress' in TaskManager.COLUMNS
        assert 'done' in TaskManager.COLUMNS
        assert 'archive' in TaskManager.COLUMNS