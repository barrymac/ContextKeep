const COLUMNS = (typeof BOARD_COLUMNS !== 'undefined' ? BOARD_COLUMNS : [
    { id: 'blocked', name: 'Blocked', icon: '🔴' },
    { id: 'ready', name: 'Ready', icon: '📋' },
    { id: 'in_progress', name: 'In Progress', icon: '⚡' },
    { id: 'done', name: 'Done', icon: '✅' },
    { id: 'archive', name: 'Archive', icon: '📦' },
]).map(c => typeof c === 'string' ? { id: c, name: c, icon: '📋' } : c);

const BOARD = typeof BOARD_ID !== 'undefined' ? BOARD_ID : 'default';
const API_BASE = `/api/boards/${BOARD}/tasks`;

const COLUMN_ORDER = (() => {
    const order = {};
    COLUMNS.forEach((col, i) => { order[col.id] = COLUMNS[i + 1]?.id || null; });
    return order;
})();

const PRIORITY_COLORS = {
    high:   { bg: 'rgba(239,68,68,0.15)',   text: '#ef4444' },
    medium: { bg: 'rgba(251,191,36,0.15)',  text: '#fbbf24' },
    low:    { bg: 'rgba(34,197,94,0.15)',   text: '#22c55e' },
};

let tasks = [];
let currentEditKey = null;
let draggedTaskKey = null;

document.addEventListener('DOMContentLoaded', () => {
    populateColumnSelect('newTaskColumn');
    loadTasks();
    setupEventListeners();
    loadBoardSwitcher();
});

function populateColumnSelect(selectId) {
    const select = document.getElementById(selectId);
    if (!select) return;
    select.innerHTML = COLUMNS.map(c => `<option value="${c.id}">${c.name}</option>`).join('');
}

async function loadTasks() {
    try {
        const res = await fetch(API_BASE);
        const data = await res.json();
        if (data.success) {
            tasks = data.tasks || [];
            renderBoard();
            updateTaskCount();
        }
    } catch (e) {
        showError('Failed to load tasks');
    }
}

async function createTask(taskData) {
    try {
        const res = await fetch(API_BASE, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(taskData),
        });
        const data = await res.json();
        if (data.success) { closeAllModals(); loadTasks(); }
        else showError(data.error || 'Failed to create task');
    } catch (e) {
        showError('Failed to create task');
    }
}

async function moveTask(key, column, position = null) {
    try {
        const res = await fetch(`${API_BASE}/${encodeURIComponent(key)}/move`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ column, position }),
        });
        const data = await res.json();
        if (data.success) loadTasks();
        else showError(data.error || 'Failed to move task');
    } catch (e) {
        showError('Failed to move task');
    }
}

async function updateTask(key, updates) {
    try {
        const res = await fetch(`${API_BASE}/${encodeURIComponent(key)}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(updates),
        });
        const data = await res.json();
        if (data.success) { closeModal('editTaskModal'); loadTasks(); }
        else showError(data.error || 'Failed to update task');
    } catch (e) {
        showError('Failed to update task');
    }
}

async function deleteTask(key) {
    if (!confirm('Delete this task?')) return;
    try {
        const res = await fetch(`${API_BASE}/${encodeURIComponent(key)}`, { method: 'DELETE' });
        const data = await res.json();
        if (data.success) loadTasks();
        else showError(data.error || 'Failed to delete task');
    } catch (e) {
        showError('Failed to delete task');
    }
}

async function syncTasks() {
    const btn = document.getElementById('syncBtn');
    btn.disabled = true;
    btn.textContent = 'Syncing...';
    try {
        const res = await fetch(`${API_BASE}/sync`, { method: 'POST' });
        const data = await res.json();
        if (data.success) { loadTasks(); showSuccess(`Synced ${data.synced_count || 0} tasks`); }
        else showError(data.error || 'Sync failed');
    } catch (e) {
        showError('Sync failed');
    } finally {
        btn.disabled = false;
        btn.textContent = '↻ Sync';
    }
}

async function loadBoardSwitcher() {
    try {
        const res = await fetch('/api/boards');
        const data = await res.json();
        if (!data.success) return;
        const list = document.getElementById('boardList');
        if (!list) return;
        list.innerHTML = data.boards.map(b => `
            <a href="/board/${encodeURIComponent(b.board_id)}"
               class="board-switcher-item${b.board_id === BOARD ? ' active' : ''}">
                📋 ${escapeHtml(b.name)}
            </a>
        `).join('');
    } catch (e) {}
}

async function createBoard() {
    const board_id = document.getElementById('newBoardId').value.trim().replace(/\s+/g, '_').toLowerCase();
    const name = document.getElementById('newBoardName').value.trim();
    const description = document.getElementById('newBoardDesc').value.trim();
    if (!board_id || !name) { alert('Board ID and name are required'); return; }
    try {
        const res = await fetch('/api/boards', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ board_id, name, description }),
        });
        const data = await res.json();
        if (data.success) {
            window.location.href = `/board/${board_id}`;
        } else {
            showError(data.error || 'Failed to create board');
        }
    } catch (e) {
        showError('Failed to create board');
    }
}

function renderBoard() {
    const board = document.getElementById('kanbanBoard');
    board.innerHTML = '';
    COLUMNS.forEach(col => board.appendChild(createColumn(col)));
}

function createColumn(col) {
    const columnTasks = tasks.filter(t => t.column === col.id);
    const el = document.createElement('div');
    el.className = 'kanban-column';
    el.dataset.columnId = col.id;
    el.innerHTML = `
        <div class="column-header">
            <span class="column-icon">${col.icon || '📋'}</span>
            <h3 class="column-title">${escapeHtml(col.name)}</h3>
            <span class="column-count">${columnTasks.length}</span>
        </div>
        <div class="column-body" data-column="${col.id}">
            ${columnTasks.map(task => createTaskCard(task)).join('')}
        </div>
    `;
    const dropZone = el.querySelector('.column-body');
    dropZone.addEventListener('dragover', handleDragOver);
    dropZone.addEventListener('dragleave', handleDragLeave);
    dropZone.addEventListener('drop', handleDrop);
    return el;
}

function createTaskCard(task) {
    const priority = task.priority || 'medium';
    const priorityStyle = PRIORITY_COLORS[priority] || PRIORITY_COLORS.medium;
    const taskId = task.key.replace('job_task_', 'T-').substring(0, 10);
    const canMoveNext = COLUMN_ORDER[task.column] !== null;
    return `
        <div class="task-card" draggable="true" data-task-key="${escapeHtml(task.key)}">
            <div class="task-header">
                <span class="task-id">${escapeHtml(taskId)}</span>
                <span class="task-priority" style="background:${priorityStyle.bg};color:${priorityStyle.text}">
                    ${escapeHtml(priority.toUpperCase())}
                </span>
            </div>
            <div class="task-title">${escapeHtml(task.title || 'Untitled Task')}</div>
            <div class="task-actions">
                ${canMoveNext ? `<button class="task-action-btn" onclick="moveToNext('${escapeHtml(task.key)}','${task.column}')" title="Move forward">→</button>` : ''}
                <button class="task-action-btn" onclick="openEditModal('${escapeHtml(task.key)}')" title="Edit">✏️</button>
                <button class="task-action-btn task-action-delete" onclick="deleteTask('${escapeHtml(task.key)}')" title="Delete">🗑️</button>
            </div>
        </div>
    `;
}

function handleDragStart(e) {
    draggedTaskKey = e.target.dataset.taskKey;
    e.target.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', draggedTaskKey);
}

function handleDragEnd(e) {
    e.target.classList.remove('dragging');
    document.querySelectorAll('.column-body').forEach(c => c.classList.remove('drag-over'));
    draggedTaskKey = null;
}

function handleDragOver(e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    e.currentTarget.classList.add('drag-over');
}

function handleDragLeave(e) { e.currentTarget.classList.remove('drag-over'); }

function handleDrop(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('drag-over');
    const targetColumn = e.currentTarget.dataset.column;
    if (!draggedTaskKey || !targetColumn) return;
    const cards = e.currentTarget.querySelectorAll('.task-card');
    let position = 0;
    cards.forEach((card, i) => {
        if (card.dataset.taskKey !== draggedTaskKey) {
            const rect = card.getBoundingClientRect();
            if (e.clientY > rect.top + rect.height / 2) position = i + 1;
        }
    });
    moveTask(draggedTaskKey, targetColumn, position);
}

function moveToNext(key, currentColumn) {
    const next = COLUMN_ORDER[currentColumn];
    if (next) moveTask(key, next);
}

function openEditModal(key) {
    const task = tasks.find(t => t.key === key);
    if (!task) return;
    currentEditKey = key;
    document.getElementById('editTaskTitle').value = task.title || '';
    document.getElementById('editTaskContent').value = task.content || '';
    document.getElementById('editTaskPriority').value = task.priority || 'medium';
    document.getElementById('editTaskModal').style.display = 'block';
}

function closeModal(id) {
    document.getElementById(id).style.display = 'none';
    if (id === 'editTaskModal') currentEditKey = null;
}

function closeAllModals() {
    document.querySelectorAll('.modal').forEach(m => m.style.display = 'none');
    currentEditKey = null;
}

function setupEventListeners() {
    document.getElementById('newTaskBtn').addEventListener('click', () => {
        document.getElementById('newTaskModal').style.display = 'block';
    });

    document.getElementById('createTaskBtn').addEventListener('click', () => {
        const taskData = {
            key: document.getElementById('newTaskId').value.trim(),
            title: document.getElementById('newTaskTitle').value.trim(),
            content: document.getElementById('newTaskContent').value.trim(),
            column: document.getElementById('newTaskColumn').value,
            priority: document.getElementById('newTaskPriority').value,
        };
        if (!taskData.title) { alert('Task title is required'); return; }
        createTask(taskData);
    });

    document.getElementById('saveTaskBtn').addEventListener('click', () => {
        if (!currentEditKey) return;
        updateTask(currentEditKey, {
            title: document.getElementById('editTaskTitle').value.trim(),
            content: document.getElementById('editTaskContent').value.trim(),
            priority: document.getElementById('editTaskPriority').value,
        });
    });

    document.getElementById('syncBtn').addEventListener('click', syncTasks);

    const boardSwitcherBtn = document.getElementById('boardSwitcherBtn');
    const boardSwitcherMenu = document.getElementById('boardSwitcherMenu');
    if (boardSwitcherBtn) {
        boardSwitcherBtn.addEventListener('click', (e) => {
            e.stopPropagation();
            const isVisible = boardSwitcherMenu.style.display !== 'none';
            boardSwitcherMenu.style.display = isVisible ? 'none' : 'block';
        });
        document.addEventListener('click', () => { boardSwitcherMenu.style.display = 'none'; });
    }

    const newBoardBtn = document.getElementById('newBoardBtn');
    if (newBoardBtn) {
        newBoardBtn.addEventListener('click', () => {
            boardSwitcherMenu.style.display = 'none';
            document.getElementById('newBoardModal').style.display = 'block';
        });
    }

    const createBoardBtn = document.getElementById('createBoardBtn');
    if (createBoardBtn) createBoardBtn.addEventListener('click', createBoard);

    document.querySelectorAll('.modal .close').forEach(btn => {
        btn.addEventListener('click', closeAllModals);
    });

    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) closeAllModals();
    });

    document.getElementById('searchInput').addEventListener('input', (e) => {
        filterTasks(e.target.value.toLowerCase());
    });

    document.getElementById('kanbanBoard').addEventListener('dragstart', (e) => {
        if (e.target.classList.contains('task-card')) handleDragStart(e);
    });

    document.getElementById('kanbanBoard').addEventListener('dragend', (e) => {
        if (e.target.classList.contains('task-card')) handleDragEnd(e);
    });
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

function updateTaskCount() {
    const el = document.getElementById('taskCount');
    if (el) el.textContent = tasks.length;
}

function filterTasks(query) {
    document.querySelectorAll('.task-card').forEach(card => {
        const title = card.querySelector('.task-title')?.textContent.toLowerCase() || '';
        const key = card.dataset.taskKey?.toLowerCase() || '';
        card.style.display = (title.includes(query) || key.includes(query)) ? '' : 'none';
    });
}

function showSuccess(msg) { console.log('Success:', msg); }
function showError(msg) { alert('Error: ' + msg); }
