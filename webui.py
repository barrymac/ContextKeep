#!/usr/bin/env python3
"""
ContextKeep V1.2 - WebUI Server
Provides a modern web interface for memory management
"""

from flask import Flask, render_template, jsonify, request, redirect, url_for, abort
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
import uuid as _uuid

def _enrich_tasks(tasks):
    enriched = []
    for task in tasks:
        task_id = task['task_id']
        memory = memory_manager.retrieve_memory(task_id)
        enriched.append({
            'task_id': task_id,
            'key': task_id,
            'title': task.get('title', task_id),
            'description': task.get('description', ''),
            'content': memory.get('content', '') if memory else '',
            'column': task['column'],
            'position': task['position'],
            'priority': task.get('priority', 'medium'),
            'assignee': task.get('assignee', ''),
            'created_at': task.get('created_at', ''),
            'updated_at': task.get('updated_at', ''),
            'tags': memory.get('tags', []) if memory else [],
            'board_id': task.get('board_id', 'default'),
        })
    return enriched

def _make_task_id(key, board_id):
    prefix = 'job_task_'
    if key:
        return key if key.startswith(prefix) else f'{prefix}{key}'
    return f'{prefix}{board_id}_{_uuid.uuid4().hex[:8]}'

@app.route('/job-board')
def job_board_redirect():
    return redirect(url_for('kanban_board', board_id='default'))

@app.route('/board/<board_id>')
def kanban_board(board_id):
    board = task_manager.get_board(board_id)
    if board is None:
        abort(404)
    return render_template('kanban.html', board=board)

@app.route('/api/boards', methods=['GET'])
def list_boards():
    try:
        boards = task_manager.list_boards()
        return jsonify({'success': True, 'boards': boards})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards', methods=['POST'])
def create_board():
    try:
        data = request.json
        board_id = data.get('board_id', '').strip().replace(' ', '_').lower()
        name = data.get('name', '').strip()
        if not board_id or not name:
            return jsonify({'success': False, 'error': 'board_id and name required'}), 400
        if task_manager.get_board(board_id):
            return jsonify({'success': False, 'error': 'Board already exists'}), 409
        board = task_manager.create_board(
            board_id=board_id,
            name=name,
            description=data.get('description', ''),
            columns=data.get('columns'),
        )
        return jsonify({'success': True, 'board': board})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>', methods=['GET'])
def get_board(board_id):
    board = task_manager.get_board(board_id)
    if board is None:
        return jsonify({'success': False, 'error': 'Board not found'}), 404
    return jsonify({'success': True, 'board': board})

@app.route('/api/boards/<board_id>', methods=['PUT'])
def update_board(board_id):
    try:
        data = request.json
        board = task_manager.update_board(board_id, name=data.get('name'),
                                          description=data.get('description'),
                                          columns=data.get('columns'))
        if board is None:
            return jsonify({'success': False, 'error': 'Board not found'}), 404
        return jsonify({'success': True, 'board': board})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>', methods=['DELETE'])
def delete_board(board_id):
    try:
        if board_id == 'default':
            return jsonify({'success': False, 'error': 'Cannot delete default board'}), 400
        task_manager.delete_board(board_id)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks', methods=['GET'])
def get_board_tasks(board_id):
    try:
        tasks = task_manager.get_all_tasks(board_id=board_id)
        return jsonify({'success': True, 'tasks': _enrich_tasks(tasks)})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks', methods=['POST'])
def create_board_task(board_id):
    try:
        data = request.json
        title = data.get('title', 'Untitled Task')
        description = data.get('description', '')
        column = data.get('column', 'ready')
        tags = data.get('tags', [])
        task_id = _make_task_id(data.get('key', ''), board_id)
        task = task_manager.create_task(task_id=task_id, title=title,
                                        column=column, description=description,
                                        board_id=board_id)
        memory_manager.store_memory(task_id, data.get('content', description), tags, title)
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks/<key>/move', methods=['PUT'])
def move_board_task(board_id, key):
    try:
        new_column = request.json.get('column', 'ready')
        task = task_manager.move_task(key, new_column)
        if task is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks/<key>', methods=['PUT'])
def update_board_task(board_id, key):
    try:
        data = request.json
        title = data.get('title', '')
        description = data.get('description', '')
        tags = data.get('tags', [])
        content = data.get('content', description)
        if task_manager.get_task(key) is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        memory_manager.store_memory(key, content, tags, title)
        task = task_manager.update_task(key, title=title, description=description)
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks/<key>', methods=['DELETE'])
def delete_board_task(board_id, key):
    try:
        if task_manager.get_task(key) is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        task_manager.delete_task(key)
        memory_manager.delete_memory(key)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/boards/<board_id>/tasks/sync', methods=['POST'])
def sync_board_tasks(board_id):
    try:
        all_memories = memory_manager.list_memories()
        task_memories = [m for m in all_memories if m['key'].startswith('job_task_')]
        synced_count = 0
        for mem in task_memories:
            task_id = mem['key']
            if task_manager.get_task(task_id) is None:
                column = task_manager.detect_column_from_tags(mem.get('tags', []))
                task_manager.create_task(task_id=task_id, title=mem.get('title', task_id),
                                         column=column, description=mem.get('content', '')[:200],
                                         board_id=board_id)
                synced_count += 1
        return jsonify({'success': True, 'synced_count': synced_count})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks', methods=['GET'])
def get_tasks():
    try:
        return jsonify({'success': True, 'tasks': _enrich_tasks(task_manager.get_all_tasks('default'))})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks', methods=['POST'])
def create_task():
    try:
        data = request.json
        title = data.get('title', 'Untitled Task')
        description = data.get('description', '')
        column = data.get('column', 'ready')
        tags = data.get('tags', [])
        task_id = _make_task_id(data.get('key', ''), 'default')
        task = task_manager.create_task(task_id=task_id, title=title,
                                        column=column, description=description,
                                        board_id='default')
        memory_manager.store_memory(task_id, data.get('content', description), tags, title)
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>/move', methods=['PUT'])
def move_task(key):
    try:
        task = task_manager.move_task(key, request.json.get('column', 'ready'))
        if task is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['PUT'])
def update_task(key):
    try:
        data = request.json
        title = data.get('title', '')
        description = data.get('description', '')
        tags = data.get('tags', [])
        content = data.get('content', description)
        if task_manager.get_task(key) is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        memory_manager.store_memory(key, content, tags, title)
        task = task_manager.update_task(key, title=title, description=description)
        return jsonify({'success': True, 'task': task})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/<key>', methods=['DELETE'])
def delete_task(key):
    try:
        if task_manager.get_task(key) is None:
            return jsonify({'success': False, 'error': 'Task not found'}), 404
        task_manager.delete_task(key)
        memory_manager.delete_memory(key)
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/tasks/sync', methods=['POST'])
def sync_tasks():
    try:
        all_memories = memory_manager.list_memories()
        task_memories = [m for m in all_memories if m['key'].startswith('job_task_')]
        synced_count = 0
        for mem in task_memories:
            task_id = mem['key']
            if task_manager.get_task(task_id) is None:
                column = task_manager.detect_column_from_tags(mem.get('tags', []))
                task_manager.create_task(task_id=task_id, title=mem.get('title', task_id),
                                         column=column, description=mem.get('content', '')[:200],
                                         board_id='default')
                synced_count += 1
        return jsonify({'success': True, 'synced_count': synced_count})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 500

if __name__ == '__main__':
    import os
    debug = os.environ.get('FLASK_DEBUG', '0') == '1'
    port = int(os.environ.get('WEBUI_PORT', '5001'))
    app.run(host='0.0.0.0', port=port, debug=debug)
