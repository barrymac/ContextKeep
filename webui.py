#!/usr/bin/env python3
"""
ContextKeep V1.2 - WebUI Server
Provides a modern web interface for memory management
"""

from flask import Flask, render_template, jsonify, request
from datetime import datetime
from pathlib import Path
import sys
import os

# Add parent directory to path to import memory_manager
sys.path.insert(0, str(Path(__file__).parent))
from core.memory_manager import memory_manager

app = Flask(__name__)

@app.route('/')
def index():
    """Serve the main WebUI page"""
    return render_template('index.html')

@app.route('/api/memories', methods=['GET'])
def list_memories():
    """Get all memories"""
    try:
        memories = memory_manager.list_memories()
        return jsonify({'success': True, 'memories': memories})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/memories/<key>', methods=['GET'])
def get_memory(key):
    """Get a specific memory by key"""
    try:
        memory = memory_manager.retrieve_memory(key)
        if memory:
            return jsonify({'success': True, 'memory': memory})
        return jsonify({'success': False, 'error': 'Memory not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/memories', methods=['POST'])
def create_memory():
    """Create a new memory"""
    try:
        data = request.json
        key = data.get('key', '')
        title = data.get('title', '')
        content = data.get('content', '')
        tags = data.get('tags', [])
        
        if not key:
            return jsonify({'success': False, 'error': 'Key is required'}), 400
        
        # Add creation timestamp
        timestamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
        content_with_log = f"{content}\n\n---\n**Created:** {timestamp}"
        
        result = memory_manager.store_memory(key, content_with_log, tags, title)
        return jsonify({'success': True, 'memory': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/memories/<key>', methods=['PUT'])
def update_memory(key):
    """Update a memory (including title)"""
    try:
        data = request.json
        content = data.get('content', '')
        title = data.get('title', '')
        tags = data.get('tags', [])
        action = data.get('action', 'Manual Edit')  # Track what kind of edit
        
        # Get existing memory to check for changes
        existing = memory_manager.retrieve_memory(key)
        
        # Create detailed edit log
        timestamp = datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')
        
        # Determine what changed
        changes = []
        if existing:
            if existing.get('title') != title:
                changes.append(f"Title changed from '{existing.get('title')}' to '{title}'")
            if existing.get('content') != content:
                changes.append("Content modified")
        
        # Build log entry
        if changes:
            change_description = " | ".join(changes)
            log_entry = f"\n\n---\n**{timestamp} | {action}**\n{change_description}"
        else:
            log_entry = f"\n\n---\n**{timestamp} | {action}**"
        
        content_with_log = f"{content}{log_entry}"
        
        result = memory_manager.store_memory(key, content_with_log, tags, title)
        return jsonify({'success': True, 'memory': result})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/memories/<key>', methods=['DELETE'])
def delete_memory(key):
    """Delete a memory"""
    try:
        success = memory_manager.delete_memory(key)
        if success:
            return jsonify({'success': True})
        return jsonify({'success': False, 'error': 'Memory not found'}), 404
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/search', methods=['GET'])
def search_memories():
    """Search memories"""
    try:
        query = request.args.get('q', '')
        results = memory_manager.search_memories(query)
        return jsonify({'success': True, 'memories': results})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

# === Task/Kanban API Routes ===
from core.task_manager import task_manager

@app.route('/job-board')
def kanban_board():
    """Serve the Kanban board page"""
    return render_template('kanban.html')

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    """Get all tasks, merge with memory content"""
    try:
        # Get all tasks from SQLite
        tasks = task_manager.get_all_tasks()

        # Merge with memory content
        enriched_tasks = []
        for task in tasks:
            task_id = task['task_id']
            # Try to get additional content from memory
            memory = memory_manager.retrieve_memory(task_id)
            enriched_task = {
                'task_id': task_id,
                'key': task_id,  # For JS compatibility
                'title': task.get('title', task_id),
                'description': task.get('description', ''),
                'content': '',
                'column': task['column'],
                'position': task['position'],
                'priority': task.get('priority', 'medium'),
                'assignee': task.get('assignee', ''),
                'created_at': task.get('created_at', ''),
                'updated_at': task.get('updated_at', ''),
                'tags': []
            }
            # Add memory content if available
            if memory:
                enriched_task['content'] = memory.get('content', '')
                enriched_task['tags'] = memory.get('tags', [])
            enriched_tasks.append(enriched_task)

        return jsonify({'success': True, 'tasks': enriched_tasks})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks', methods=['POST'])
def create_task():
    """Create memory + SQLite entry, auto-prefix key with 'job_task_'"""
    try:
        data = request.json
        title = data.get('title', 'Untitled Task')
        description = data.get('description', '')
        column = data.get('column', 'ready')
        tags = data.get('tags', [])
        key = data.get('key', '')

        # Auto-prefix key with 'job_task_' if not already prefixed
        if key:
            if not key.startswith('job_task_'):
                task_id = f'job_task_{key}'
            else:
                task_id = key
        else:
            # Generate a unique key
            import uuid
            task_id = f'job_task_{uuid.uuid4().hex[:8]}'

        # Create in SQLite
        task = task_manager.create_task(
            task_id=task_id,
            title=title,
            column=column,
            description=description
        )

        # Create in memory storage
        content = data.get('content', description)
        memory_manager.store_memory(task_id, content, tags, title)

        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>/move', methods=['PUT'])
def move_task(key):
    """Move task to different column"""
    try:
        data = request.json
        new_column = data.get('column', 'ready')

        task = task_manager.move_task(key, new_column)
        if task is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404

        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['PUT'])
def update_task(key):
    """Update task content and metadata"""
    try:
        data = request.json
        title = data.get('title', '')
        description = data.get('description', '')
        tags = data.get('tags', [])
        content = data.get('content', description)

        # Get existing task
        existing_task = task_manager.get_task(key)
        if existing_task is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404

        # Update memory storage
        memory_manager.store_memory(key, content, tags, title)

        # Update SQLite metadata
        task = task_manager.update_task(key, title=title, description=description)

        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['DELETE'])
def delete_task(key):
    """Delete from both memory and SQLite"""
    try:
        # Check if task exists
        task = task_manager.get_task(key)
        if task is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404

        # Delete from SQLite
        task_manager.delete_task(key)

        # Delete from memory storage
        memory_manager.delete_memory(key)

        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/sync', methods=['POST'])
def sync_tasks():
    """Sync task memories to SQLite index"""
    try:
        # Get all memories with job_task_ prefix
        all_memories = memory_manager.list_memories()
        task_memories = [m for m in all_memories if m['key'].startswith('job_task_')]

        synced_count = 0
        for mem in task_memories:
            task_id = mem['key']
            # Check if task exists in SQLite
            existing = task_manager.get_task(task_id)
            if existing is None:
                # Detect column from tags
                tags = mem.get('tags', [])
                column = task_manager.detect_column_from_tags(tags)

                # Create task in SQLite
                task_manager.create_task(
                    task_id=task_id,
                    title=mem.get('title', task_id),
                    column=column,
                    description=mem.get('content', '')[:200]
                )
                synced_count += 1

        return jsonify({'success': True, 'synced_count': synced_count})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    print("🌐 Starting ContextKeep V1.2 WebUI...")
    print("📍 Access at: http://localhost:5001")
    print("📋 Kanban Board: http://localhost:5001/job-board")
    app.run(host='0.0.0.0', port=5001, debug=True)
