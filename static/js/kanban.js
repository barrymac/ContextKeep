// ContextKeep - Kanban Job Board JavaScript Module

// ─── Constants ───
const COLUMNS = [
    { id: 'blocked', name: 'Blocked', icon: 'red_circle' },
    { id: 'fabio', name: "Fabio's Queue", icon: 'bust_in_silhouette' },
    { id: 'ready', name: 'Ready', icon: 'clipboard' },
    { id: 'in_progress', name: 'In Progress', icon: 'zap' },
    { id: 'done', name: 'Done', icon: 'white_check_mark' },
    { id: 'archive', name: 'Archive', icon: 'package' }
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
    'fabio': { bg: 'rgba(251, 191, 36, 0.15)', text: '#fbbf24' },
    'steve': { bg: 'rgba(124, 58, 237, 0.15)', text: '#a78bfa' },
    'scout': { bg: 'rgba(0, 212, 255, 0.15)', text: '#00d4ff' },
    'claude_code': { bg: 'rgba(59, 130, 246, 0.15)', text: '#3b82f6' }
};

const PRIORITY_COLORS = {
    'high': { bg: 'rgba(239, 68, 68, 0.15)', text: '#ef4444' },
    'medium': { bg: 'rgba(251, 191, 36, 0.15)', text: '#fbbf24' },
    'low': { bg: 'rgba(34, 197, 94, 0.15)', text: '#22c55e' }
};

// ─── State ───
let tasks = [];
let currentEditKey = null;
let draggedTaskKey = null;

// ─── Init ───
document.addEventListener('DOMContentLoaded', () => {
    loadTasks();
    setupEventListeners();
});

// ─── API Functions ───

/**
 * Load all tasks from the API and render the board
 */
async function loadTasks() {
    try {
        const response = await fetch('/api/tasks');
        const data = await response.json();
        if (data.success) {
            tasks = data.tasks || [];
            renderBoard();
            updateTaskCount();
        }
    } catch (error) {
        console.error('Error loading tasks:', error);
        showError('Failed to load tasks');
    }
}

/**
 * Create a new task
 * @param {Object} taskData - Task properties
 */
async function createTask(taskData) {
    try {
        const response = await fetch('/api/tasks', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(taskData)
        });
        const data = await response.json();
        if (data.success) {
            closeModal('newTaskModal');
            loadTasks();
        } else {
            showError(data.error || 'Failed to create task');
        }
    } catch (error) {
        console.error('Error creating task:', error);
        showError('Failed to create task');
    }
}

/**
 * Move a task to a different column
 * @param {string} key - Task key
 * @param {string} column - Target column ID
 * @param {number} position - Position in column (optional)
 */
async function moveTask(key, column, position = null) {
    try {
        const response = await fetch(`/api/tasks/${encodeURIComponent(key)}/move`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ column, position })
        });
        const data = await response.json();
        if (data.success) {
            loadTasks();
        } else {
            showError(data.error || 'Failed to move task');
        }
    } catch (error) {
        console.error('Error moving task:', error);
        showError('Failed to move task');
    }
}

/**
 * Update a task
 * @param {string} key - Task key
 * @param {Object} updates - Fields to update
 */
async function updateTask(key, updates) {
    try {
        const response = await fetch(`/api/tasks/${encodeURIComponent(key)}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(updates)
        });
        const data = await response.json();
        if (data.success) {
            closeModal('editTaskModal');
            loadTasks();
        } else {
            showError(data.error || 'Failed to update task');
        }
    } catch (error) {
        console.error('Error updating task:', error);
        showError('Failed to update task');
    }
}

/**
 * Delete a task
 * @param {string} key - Task key
 */
async function deleteTask(key) {
    if (!confirm('Are you sure you want to delete this task?')) return;

    try {
        const response = await fetch(`/api/tasks/${encodeURIComponent(key)}`, {
            method: 'DELETE'
        });
        const data = await response.json();
        if (data.success) {
            loadTasks();
        } else {
            showError(data.error || 'Failed to delete task');
        }
    } catch (error) {
        console.error('Error deleting task:', error);
        showError('Failed to delete task');
    }
}

/**
 * Sync tasks between memory store and SQLite index
 */
async function syncTasks() {
    const syncBtn = document.getElementById('syncBtn');
    syncBtn.disabled = true;
    syncBtn.textContent = 'Syncing...';

    try {
        const response = await fetch('/api/tasks/sync', {
            method: 'POST'
        });
        const data = await response.json();
        if (data.success) {
            loadTasks();
            showSuccess(`Synced ${data.synced || 0} tasks`);
        } else {
            showError(data.error || 'Sync failed');
        }
    } catch (error) {
        console.error('Error syncing tasks:', error);
        showError('Sync failed');
    } finally {
        syncBtn.disabled = false;
        syncBtn.textContent = 'Sync';
    }
}

// ─── Rendering Functions ───

/**
 * Render the complete Kanban board
 */
function renderBoard() {
    const board = document.getElementById('kanbanBoard');
    board.innerHTML = '';

    COLUMNS.forEach(col => {
        const columnEl = createColumn(col);
        board.appendChild(columnEl);
    });
}

/**
 * Create a column element
 * @param {Object} col - Column definition
 * @returns {HTMLElement}
 */
function createColumn(col) {
    const columnTasks = tasks.filter(t => t.column === col.id);
    const column = document.createElement('div');
    column.className = 'kanban-column';
    column.dataset.columnId = col.id;

    column.innerHTML = `
        <div class="column-header">
            <span class="column-icon">${col.icon}</span>
            <h3 class="column-title">${escapeHtml(col.name)}</h3>
            <span class="column-count">${columnTasks.length}</span>
        </div>
        <div class="column-body" data-column="${col.id}">
            ${columnTasks.map(task => createTaskCard(task)).join('')}
        </div>
    `;

    // Setup drop zone
    const dropZone = column.querySelector('.column-body');
    dropZone.addEventListener('dragover', handleDragOver);
    dropZone.addEventListener('dragleave', handleDragLeave);
    dropZone.addEventListener('drop', handleDrop);

    return column;
}

/**
 * Create a task card HTML string
 * @param {Object} task - Task object
 * @returns {string}
 */
function createTaskCard(task) {
    const priority = task.priority || 'medium';
    const priorityStyle = PRIORITY_COLORS[priority] || PRIORITY_COLORS.medium;
    const assignee = task.assignee || '';
    const assigneeStyle = assignee && ASSIGNEE_COLORS[assignee]
        ? ASSIGNEE_COLORS[assignee]
        : null;

    const taskId = task.key.replace('job_task_', 'T-').substring(0, 8);
    const canMoveNext = COLUMN_ORDER[task.column] !== null;

    return `
        <div class="task-card" draggable="true" data-task-key="${escapeHtml(task.key)}">
            <div class="task-header">
                <span class="task-id">${escapeHtml(taskId)}</span>
                <span class="task-priority" style="background: ${priorityStyle.bg}; color: ${priorityStyle.text}">
                    ${escapeHtml(priority.toUpperCase())}
                </span>
            </div>
            <div class="task-title">${escapeHtml(task.title || 'Untitled Task')}</div>
            ${assignee ? `
                <span class="task-assignee" style="background: ${assigneeStyle.bg}; color: ${assigneeStyle.text}">
                    ${escapeHtml(assignee)}
                </span>
            ` : ''}
            <div class="task-actions">
                ${canMoveNext ? `<button class="task-action-btn" onclick="moveToNext('${escapeHtml(task.key)}', '${task.column}')" title="Move to next column">right_arrow</button>` : ''}
                <button class="task-action-btn" onclick="openEditModal('${escapeHtml(task.key)}')" title="Edit task">memo</button>
                <button class="task-action-btn task-action-delete" onclick="deleteTask('${escapeHtml(task.key)}')" title="Delete task">wastebasket</button>
            </div>
        </div>
    `;
}

// ─── Drag and Drop Handlers ───

function handleDragStart(e) {
    draggedTaskKey = e.target.dataset.taskKey;
    e.target.classList.add('dragging');
    e.dataTransfer.effectAllowed = 'move';
    e.dataTransfer.setData('text/plain', draggedTaskKey);
}

function handleDragEnd(e) {
    e.target.classList.remove('dragging');
    document.querySelectorAll('.column-body').forEach(col => {
        col.classList.remove('drag-over');
    });
    draggedTaskKey = null;
}

function handleDragOver(e) {
    e.preventDefault();
    e.dataTransfer.dropEffect = 'move';
    e.currentTarget.classList.add('drag-over');
}

function handleDragLeave(e) {
    e.currentTarget.classList.remove('drag-over');
}

function handleDrop(e) {
    e.preventDefault();
    e.currentTarget.classList.remove('drag-over');

    const targetColumn = e.currentTarget.dataset.column;
    if (!draggedTaskKey || !targetColumn) return;

    // Calculate drop position based on Y coordinate
    const cards = e.currentTarget.querySelectorAll('.task-card');
    let position = 0;

    cards.forEach((card, index) => {
        if (card.dataset.taskKey !== draggedTaskKey) {
            const rect = card.getBoundingClientRect();
            if (e.clientY > rect.top + rect.height / 2) {
                position = index + 1;
            }
        }
    });

    moveTask(draggedTaskKey, targetColumn, position);
}

// ─── Quick Actions ───

/**
 * Move task to the next column in workflow
 * @param {string} key - Task key
 * @param {string} currentColumn - Current column ID
 */
function moveToNext(key, currentColumn) {
    const nextColumn = COLUMN_ORDER[currentColumn];
    if (nextColumn) {
        moveTask(key, nextColumn);
    }
}

// ─── Modal Functions ───

/**
 * Open the edit modal for a task
 * @param {string} key - Task key
 */
function openEditModal(key) {
    const task = tasks.find(t => t.key === key);
    if (!task) return;

    currentEditKey = key;
    document.getElementById('editTaskTitle').value = task.title || '';
    document.getElementById('editTaskContent').value = task.content || '';
    document.getElementById('editTaskPriority').value = task.priority || 'medium';
    document.getElementById('editTaskAssignee').value = task.assignee || '';

    document.getElementById('editTaskModal').style.display = 'block';
}

/**
 * Close a modal by ID
 * @param {string} modalId - Modal element ID
 */
function closeModal(modalId) {
    document.getElementById(modalId).style.display = 'none';
    if (modalId === 'editTaskModal') {
        currentEditKey = null;
    }
}

/**
 * Close all open modals
 */
function closeAllModals() {
    document.querySelectorAll('.modal').forEach(modal => {
        modal.style.display = 'none';
    });
    currentEditKey = null;
}

// ─── Event Listeners ───

function setupEventListeners() {
    // New Task button
    document.getElementById('newTaskBtn').addEventListener('click', () => {
        document.getElementById('newTaskModal').style.display = 'block';
    });

    // Create Task button
    document.getElementById('createTaskBtn').addEventListener('click', () => {
        const taskData = {
            id: document.getElementById('newTaskId').value.trim(),
            title: document.getElementById('newTaskTitle').value.trim(),
            content: document.getElementById('newTaskContent').value.trim(),
            column: document.getElementById('newTaskColumn').value,
            priority: document.getElementById('newTaskPriority').value,
            assignee: document.getElementById('newTaskAssignee').value
        };

        if (!taskData.title) {
            alert('Task title is required');
            return;
        }

        createTask(taskData);
    });

    // Save Edit button
    document.getElementById('saveTaskBtn').addEventListener('click', () => {
        if (!currentEditKey) return;

        const updates = {
            title: document.getElementById('editTaskTitle').value.trim(),
            content: document.getElementById('editTaskContent').value.trim(),
            priority: document.getElementById('editTaskPriority').value,
            assignee: document.getElementById('editTaskAssignee').value
        };

        updateTask(currentEditKey, updates);
    });

    // Sync button
    document.getElementById('syncBtn').addEventListener('click', syncTasks);

    // Modal close buttons
    document.querySelectorAll('.modal .close').forEach(btn => {
        btn.addEventListener('click', closeAllModals);
    });

    // Close modal on outside click
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) {
            closeAllModals();
        }
    });

    // Search functionality
    document.getElementById('searchInput').addEventListener('input', (e) => {
        filterTasks(e.target.value.toLowerCase());
    });

    // Setup drag events on task cards (delegated)
    document.getElementById('kanbanBoard').addEventListener('dragstart', (e) => {
        if (e.target.classList.contains('task-card')) {
            handleDragStart(e);
        }
    });

    document.getElementById('kanbanBoard').addEventListener('dragend', (e) => {
        if (e.target.classList.contains('task-card')) {
            handleDragEnd(e);
        }
    });
}

// ─── Utility Functions ───

/**
 * Escape HTML to prevent XSS
 * @param {string} text - Text to escape
 * @returns {string}
 */
function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

/**
 * Update the task count in header
 */
function updateTaskCount() {
    const countEl = document.getElementById('taskCount');
    if (countEl) {
        countEl.textContent = tasks.length;
    }
}

/**
 * Filter tasks by search query
 * @param {string} query - Search query
 */
function filterTasks(query) {
    const cards = document.querySelectorAll('.task-card');

    cards.forEach(card => {
        const title = card.querySelector('.task-title')?.textContent.toLowerCase() || '';
        const key = card.dataset.taskKey?.toLowerCase() || '';

        if (title.includes(query) || key.includes(query)) {
            card.style.display = '';
        } else {
            card.style.display = 'none';
        }
    });
}

/**
 * Show success message
 * @param {string} message
 */
function showSuccess(message) {
    // Simple alert for now - could be enhanced with toast notifications
    console.log('Success:', message);
}

/**
 * Show error message
 * @param {string} message
 */
function showError(message) {
    alert('Error: ' + message);
}