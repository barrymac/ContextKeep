"""Tests for Task API endpoints."""

import pytest
import json
import tempfile
import os
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestTaskAPI:
    """Test suite for Task API endpoints."""

    @pytest.fixture(autouse=True)
    def setup_app(self):
        """Set up test app with isolated in-memory database for each test."""
        # Import here to get fresh instances
        from webui import app
        from core.task_manager import TaskManager
        from core import task_manager as tm_module

        app.config['TESTING'] = True

        # Create a fresh in-memory task manager for this test
        self.test_task_manager = TaskManager(db_path=":memory:")

        # Monkey-patch the global task_manager
        original_task_manager = tm_module.task_manager
        tm_module.task_manager = self.test_task_manager

        # Also update the webui module's reference
        import webui
        original_webui_tm = webui.task_manager
        webui.task_manager = self.test_task_manager

        self.client = app.test_client()

        yield

        # Restore original task manager
        tm_module.task_manager = original_task_manager
        webui.task_manager = original_webui_tm

    def test_get_tasks_empty_list(self):
        """Test GET /api/tasks returns empty list initially."""
        response = self.client.get('/api/tasks')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert data['tasks'] == []

    def test_create_task(self):
        """Test POST /api/tasks creates a new task."""
        task_data = {
            'title': 'Test Task',
            'description': 'A test task description',
            'column': 'ready'
        }

        response = self.client.post(
            '/api/tasks',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'task' in data
        assert data['task']['title'] == 'Test Task'
        assert data['task']['column'] == 'ready'
        # Key should be auto-generated with 'job_task_' prefix
        assert data['task']['task_id'].startswith('job_task_')

    def test_create_task_with_custom_key(self):
        """Test POST /api/tasks with custom key gets prefixed."""
        task_data = {
            'key': 'my_custom_task',
            'title': 'Custom Key Task',
            'column': 'blocked'
        }

        response = self.client.post(
            '/api/tasks',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        # Key should be prefixed with 'job_task_'
        assert data['task']['task_id'] == 'job_task_my_custom_task'

    def test_create_task_already_prefixed(self):
        """Test POST /api/tasks with already prefixed key doesn't double-prefix."""
        task_data = {
            'key': 'job_task_existing',
            'title': 'Already Prefixed Task',
            'column': 'ready'
        }

        response = self.client.post(
            '/api/tasks',
            data=json.dumps(task_data),
            content_type='application/json'
        )

        assert response.status_code == 200
        data = json.loads(response.data)
        # Should not double-prefix
        assert data['task']['task_id'] == 'job_task_existing'

    def test_move_task(self):
        """Test PUT /api/tasks/<key>/move moves task to different column."""
        # First create a task
        create_response = self.client.post(
            '/api/tasks',
            data=json.dumps({'title': 'Move Test Task', 'column': 'ready'}),
            content_type='application/json'
        )
        task_data = json.loads(create_response.data)
        task_id = task_data['task']['task_id']

        # Move it to 'in_progress'
        move_response = self.client.put(
            f'/api/tasks/{task_id}/move',
            data=json.dumps({'column': 'in_progress'}),
            content_type='application/json'
        )

        assert move_response.status_code == 200
        data = json.loads(move_response.data)
        assert data['success'] is True
        assert data['task']['column'] == 'in_progress'

    def test_move_nonexistent_task(self):
        """Test PUT /api/tasks/<key>/move for nonexistent task returns 404."""
        response = self.client.put(
            '/api/tasks/job_task_nonexistent/move',
            data=json.dumps({'column': 'done'}),
            content_type='application/json'
        )

        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['success'] is False

    def test_update_task(self):
        """Test PUT /api/tasks/<key> updates task content."""
        # First create a task
        create_response = self.client.post(
            '/api/tasks',
            data=json.dumps({'title': 'Update Test Task', 'column': 'ready'}),
            content_type='application/json'
        )
        task_data = json.loads(create_response.data)
        task_id = task_data['task']['task_id']

        # Update it
        update_response = self.client.put(
            f'/api/tasks/{task_id}',
            data=json.dumps({
                'title': 'Updated Title',
                'description': 'Updated description',
                'tags': ['test', 'update']
            }),
            content_type='application/json'
        )

        assert update_response.status_code == 200
        data = json.loads(update_response.data)
        assert data['success'] is True
        assert data['task']['title'] == 'Updated Title'

    def test_delete_task(self):
        """Test DELETE /api/tasks/<key> removes task."""
        # First create a task
        create_response = self.client.post(
            '/api/tasks',
            data=json.dumps({'title': 'Delete Test Task', 'column': 'ready'}),
            content_type='application/json'
        )
        task_data = json.loads(create_response.data)
        task_id = task_data['task']['task_id']

        # Delete it
        delete_response = self.client.delete(f'/api/tasks/{task_id}')
        assert delete_response.status_code == 200
        data = json.loads(delete_response.data)
        assert data['success'] is True

        # Verify it's gone
        get_response = self.client.get('/api/tasks')
        tasks_data = json.loads(get_response.data)
        task_ids = [t['task_id'] for t in tasks_data['tasks']]
        assert task_id not in task_ids

    def test_delete_nonexistent_task(self):
        """Test DELETE /api/tasks/<key> for nonexistent task returns 404."""
        response = self.client.delete('/api/tasks/job_task_nonexistent')
        assert response.status_code == 404
        data = json.loads(response.data)
        assert data['success'] is False

    def test_sync_tasks(self):
        """Test POST /api/tasks/sync syncs task memories to SQLite."""
        response = self.client.post('/api/tasks/sync')
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data['success'] is True
        assert 'synced_count' in data

    def test_get_tasks_returns_tasks_with_memory_content(self):
        """Test GET /api/tasks merges memory content with SQLite metadata."""
        # Create a task
        create_response = self.client.post(
            '/api/tasks',
            data=json.dumps({'title': 'Memory Test Task', 'description': 'Test description'}),
            content_type='application/json'
        )

        # Get all tasks
        get_response = self.client.get('/api/tasks')
        assert get_response.status_code == 200
        data = json.loads(get_response.data)
        assert data['success'] is True
        assert len(data['tasks']) >= 1
        # Should have task with content from memory
        task = data['tasks'][0]
        assert 'title' in task
        assert 'column' in task