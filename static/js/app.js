// ContextKeep V1.2 WebUI — Main JavaScript

let memories = [];
let currentKey = null;
let currentView = 'grid';
let currentFilter = 'all';
let detectedAgents = { servers: {}, local: {} };

// Calendar state
let calendarYear = new Date().getFullYear();
let calendarMonth = new Date().getMonth();

// ─── Agent Icon System ───
// Known agent types that are sub-agents of servers
const KNOWN_SUBAGENTS = ['hunter', 'doctor'];

// Icon configs keyed by full prefix
const AGENT_ICONS = {
    // Scout sub-agents
    'openclaw_scout_hunter': { icon: '🏹', color: '#f97316', name: 'Hunter' },
    'openclaw_scout_doctor': { icon: '🩺', color: '#00d4ff', name: 'Scout Doctor' },

    // Server-as-agent (steve, scout themselves)
    'openclaw_steve': { icon: '🤖', color: '#7c3aed', name: 'Steve' },
    'openclaw_scout': { icon: '🔭', color: '#10b981', name: 'Scout' },

    // Other OpenClaw servers/agents
    'openclaw_gateway': { icon: '🌐', color: '#6366f1', name: 'Gateway' },
    'openclaw_vega': { icon: '🎯', color: '#f59e0b', name: 'Vega' },
    'openclaw_rook': { icon: '🏰', color: '#8b5cf6', name: 'Rook' },
    'openclaw_nova': { icon: '💫', color: '#ec4899', name: 'Nova' },
    'openclaw_frost': { icon: '❄️', color: '#06b6d4', name: 'Frost' },
    'openclaw_coder': { icon: '👨‍💻', color: '#84cc16', name: 'Coder' },
    'openclaw_axe': { icon: '🪓', color: '#ef4444', name: 'Axe' },
    'openclaw_satellite': { icon: '🛰️', color: '#a855f7', name: 'Satellite' },
    'openclaw_research': { icon: '🔬', color: '#0ea5e9', name: 'Research' },

    // Local agents
    'claude_code': { icon: '💻', color: '#3b82f6', name: 'Claude Code' },
    'claude_opus': { icon: '🧠', color: '#8b5cf6', name: 'Claude Opus' },
    'gemini_cli': { icon: '✨', color: '#ec4899', name: 'Gemini CLI' },
    'local_dev': { icon: '🖥️', color: '#6b7280', name: 'Local Dev' },

    'default': { icon: '📄', color: '#6b7280', name: 'Unknown' }
};

// ─── Agent Detection ───
function detectAgent(key) {
    const parts = key.split('_');

    // OpenClaw namespace: openclaw_[server]_[agent?]_...
    if (parts[0] === 'openclaw' && parts.length >= 3) {
        const server = parts[1]; // 'scout', 'steve', 'gateway', etc.
        const third = parts[2]; // Could be sub-agent (hunter, doctor) or topic

        // Check if third part is a known sub-agent
        let fullPrefix, agentName, displayName;

        if (KNOWN_SUBAGENTS.includes(third)) {
            // It's a sub-agent: openclaw_scout_hunter_*
            fullPrefix = `${parts[0]}_${server}_${third}`;
            agentName = third;
        } else {
            // Server IS the agent: openclaw_steve_* or openclaw_scout_*
            fullPrefix = `${parts[0]}_${server}`;
            agentName = server;
        }

        const iconConfig = AGENT_ICONS[fullPrefix] || AGENT_ICONS.default;

        return {
            server: server,
            agent: agentName,
            fullPrefix: fullPrefix,
            icon: iconConfig.icon,
            color: iconConfig.color,
            displayName: iconConfig.name
        };
    }

    // Hunter namespace: hunter_[id]_...
    if (parts[0] === 'hunter' && parts.length >= 2) {
        return {
            server: 'scout',
            agent: `${parts[0]}_${parts[1]}`,
            fullPrefix: `${parts[0]}_${parts[1]}`,
            icon: AGENT_ICONS.openclaw_scout_hunter.icon,
            color: AGENT_ICONS.openclaw_scout_hunter.color,
            displayName: `Hunter ${parts[1].toUpperCase()}`
        };
    }

    // Local agents with underscores in name: claude_code, claude_opus, local_dev
    // Keys like 'claude_code_clawwork_identity' split into ['claude', 'code', 'clawwork', ...]
    const first = parts[0];
    const second = parts[1];

    // Check for known two-part prefixes
    const twoPartPrefixes = ['claude_code', 'claude_opus', 'local_dev', 'gemini_cli'];
    const combined = `${first}_${second}`;

    let localAgent, iconConfig;
    if (twoPartPrefixes.includes(combined)) {
        localAgent = combined;
        iconConfig = AGENT_ICONS[localAgent] || AGENT_ICONS.default;
    } else {
        localAgent = first;
        iconConfig = AGENT_ICONS[localAgent] || AGENT_ICONS.default;
    }

    return {
        server: 'local',
        agent: localAgent,
        fullPrefix: localAgent,
        icon: iconConfig.icon,
        color: iconConfig.color,
        displayName: iconConfig.name
    };
}

// ─── Build Agent Tree ───
function buildAgentTree(memories) {
    const tree = { servers: {}, local: {} };

    memories.forEach(mem => {
        const agentInfo = detectAgent(mem.key);

        if (agentInfo.server === 'local') {
            if (!tree.local[agentInfo.agent]) {
                tree.local[agentInfo.agent] = {
                    ...agentInfo,
                    count: 0,
                    keys: []
                };
            }
            tree.local[agentInfo.agent].count++;
            tree.local[agentInfo.agent].keys.push(mem.key);
        } else {
            // Server-based agent
            const serverName = agentInfo.server;
            if (!tree.servers[serverName]) {
                tree.servers[serverName] = { agents: {} };
            }
            if (!tree.servers[serverName].agents[agentInfo.fullPrefix]) {
                tree.servers[serverName].agents[agentInfo.fullPrefix] = {
                    ...agentInfo,
                    count: 0,
                    keys: []
                };
            }
            tree.servers[serverName].agents[agentInfo.fullPrefix].count++;
            tree.servers[serverName].agents[agentInfo.fullPrefix].keys.push(mem.key);
        }
    });

    detectedAgents = tree;
    return tree;
}

// ─── Render Sidebar ───
function renderSidebar(tree) {
    const serverTree = document.getElementById('serverTree');
    const localTree = document.getElementById('localTree');
    const allCount = document.getElementById('allCount');

    allCount.textContent = memories.length;

    // Render servers - group agents by server
    let serverHTML = '';
    const serverNames = Object.keys(tree.servers).sort();

    serverNames.forEach(serverName => {
        const server = tree.servers[serverName];
        const agents = Object.values(server.agents);
        const totalServerCount = agents.reduce((sum, a) => sum + a.count, 0);

        // Only show server as expandable group if it has multiple distinct agents
        // Otherwise just show the single agent directly
        const uniqueAgents = new Set(agents.map(a => a.fullPrefix));
        const serverIcon = AGENT_ICONS[`openclaw_${serverName}`]?.icon || '📡';

        if (uniqueAgents.size === 1 && agents[0].fullPrefix === `openclaw_${serverName}`) {
            // Single agent that IS the server - show as one button
            const agent = agents[0];
            serverHTML += `
                <button class="sidebar-item" data-filter="${agent.fullPrefix}">
                    <span class="sidebar-icon">${agent.icon}</span>
                    <span class="sidebar-label">${agent.displayName}</span>
                    <span class="sidebar-count">${agent.count}</span>
                </button>`;
        } else {
            // Multiple agents or sub-agents - show server label then agents
            serverHTML += `
                <div class="sidebar-group-label">
                    <span class="sidebar-icon">${serverIcon}</span>
                    <span class="sidebar-label">${serverName.charAt(0).toUpperCase() + serverName.slice(1)}</span>
                    <span class="sidebar-count">${totalServerCount}</span>
                </div>`;

            agents.forEach(agent => {
                serverHTML += `
                    <button class="sidebar-item sidebar-subitem" data-filter="${agent.fullPrefix}">
                        <span class="sidebar-icon">${agent.icon}</span>
                        <span class="sidebar-label">${agent.displayName}</span>
                        <span class="sidebar-count">${agent.count}</span>
                    </button>`;
            });
        }
    });

    serverTree.innerHTML = serverHTML || '<div class="sidebar-item"><span class="sidebar-label" style="color: var(--text-dim)">No servers</span></div>';

    // Render local agents
    let localHTML = '';
    Object.values(tree.local).forEach(agent => {
        localHTML += `
            <button class="sidebar-item" data-filter="${agent.fullPrefix}">
                <span class="sidebar-icon">${agent.icon}</span>
                <span class="sidebar-label">${agent.displayName}</span>
                <span class="sidebar-count">${agent.count}</span>
            </button>`;
    });

    localTree.innerHTML = localHTML || '<div class="sidebar-item"><span class="sidebar-label" style="color: var(--text-dim)">No local agents</span></div>';

    // Add click handlers
    document.querySelectorAll('.sidebar-item[data-filter]').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.sidebar-item').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            applyFilter(btn.dataset.filter);
        });
    });
}

// ─── Apply Filter ───
function applyFilter(filter) {
    currentFilter = filter;
    const statLabel = document.getElementById('statLabel');

    let filtered;
    if (filter === 'all') {
        filtered = memories;
        statLabel.textContent = 'Memories';
    } else if (filter.startsWith('server_')) {
        // Filter by server
        const serverName = filter.replace('server_', '');
        filtered = memories.filter(mem => {
            const agentInfo = detectAgent(mem.key);
            return agentInfo.server === serverName;
        });
        statLabel.textContent = `${serverName.charAt(0).toUpperCase() + serverName.slice(1)}`;
    } else {
        // Filter by agent prefix
        filtered = memories.filter(mem => mem.key.startsWith(filter + '_') || mem.key.startsWith(filter));
        const agentInfo = detectAgent(filter + '_test');
        statLabel.textContent = agentInfo.displayName || 'Filtered';
    }

    updateMemoryCount(filtered.length);
    renderMemories(filtered);
}

// ─── Init ───
document.addEventListener('DOMContentLoaded', () => {
    loadMemories();
    setupEventListeners();
});

// ─── Event Listeners ───
function setupEventListeners() {
    // Search
    document.getElementById('searchInput').addEventListener('input', (e) => {
        filterMemories(e.target.value.toLowerCase());
    });

    // View toggles
    document.getElementById('gridViewBtn').addEventListener('click', () => switchView('grid'));
    document.getElementById('listViewBtn').addEventListener('click', () => switchView('list'));
    document.getElementById('calendarViewBtn').addEventListener('click', () => switchView('calendar'));

    // New Memory button
    document.getElementById('newMemoryBtn').addEventListener('click', openNewMemoryModal);

    // Modal close buttons
    document.querySelectorAll('.close').forEach(btn => {
        btn.addEventListener('click', closeAllModals);
    });

    // Close modal on outside click
    window.addEventListener('click', (e) => {
        if (e.target.classList.contains('modal')) closeAllModals();
    });

    // Save buttons
    document.getElementById('saveNewBtn').addEventListener('click', saveNewMemory);
    document.getElementById('saveEditBtn').addEventListener('click', saveEdit);
    document.getElementById('confirmDeleteBtn').addEventListener('click', confirmDelete);
}

// ─── View Switching ───
function switchView(view) {
    currentView = view;

    document.querySelectorAll('.view-controls .btn').forEach(btn => btn.classList.remove('active'));
    document.getElementById(`${view}ViewBtn`).classList.add('active');

    const gridContainer = document.getElementById('memoriesContainer');
    const calendarContainer = document.getElementById('calendarContainer');

    if (view === 'calendar') {
        gridContainer.style.display = 'none';
        calendarContainer.style.display = 'flex';
        renderCalendar();
    } else {
        gridContainer.style.display = view === 'grid' ? 'grid' : 'block';
        calendarContainer.style.display = 'none';
        gridContainer.className = view === 'grid' ? 'memories-grid' : 'memories-list';
        renderMemories(memories);
    }
}

// ─── Load Memories ───
async function loadMemories() {
    try {
        const response = await fetch('/api/memories');
        const data = await response.json();
        if (data.success) {
            memories = data.memories;
            const tree = buildAgentTree(memories);
            renderSidebar(tree);
            renderMemories(memories);
            updateMemoryCount(memories.length);
        }
    } catch (error) {
        console.error('Error loading memories:', error);
    }
}

function updateMemoryCount(count) {
    const el = document.getElementById('memoryCount');
    if (el) el.textContent = count;
}

// ─── Render Memory Cards ───
function renderMemories(memoriesToRender) {
    const container = document.getElementById('memoriesContainer');

    if (memoriesToRender.length === 0) {
        container.innerHTML = '<p class="loading">No memories found.</p>';
        return;
    }

    container.innerHTML = memoriesToRender.map(mem => {
        const agentInfo = detectAgent(mem.key);
        const tags = (mem.tags || []);
        const tagHTML = tags.length > 0
            ? tags.slice(0, 4).map(t => `<span class="tag-chip">${escapeHtml(t)}</span>`).join('')
            : '';
        const charCount = mem.chars ? formatChars(mem.chars) : '';
        const charBadge = charCount ? `<span class="char-badge">${charCount}</span>` : '';

        return `
        <div class="memory-card" data-agent="${agentInfo.fullPrefix}">
            <div class="agent-badge" data-agent="${agentInfo.fullPrefix}">
                <span class="agent-badge-icon">${agentInfo.icon}</span>
                <span class="agent-badge-name">${agentInfo.displayName}</span>
            </div>
            <h3>${escapeHtml(mem.title || mem.key)}</h3>
            <div class="card-key">${escapeHtml(mem.key)}</div>
            <p class="meta">${formatTimestamp(mem.updated_at)}</p>
            <p class="snippet">${escapeHtml(mem.snippet || '')}</p>
            <div class="card-footer">
                <div class="card-tags">${tagHTML}</div>
                ${charBadge}
            </div>
            <div class="card-actions">
                <button class="btn btn-primary" onclick="viewMemory('${encodeKey(mem.key)}')">View</button>
                <button class="btn btn-secondary" onclick="editMemory('${encodeKey(mem.key)}')">Edit</button>
                <button class="btn btn-danger" onclick="deleteMemory('${encodeKey(mem.key)}')">Delete</button>
            </div>
        </div>`;
    }).join('');
}

function formatChars(chars) {
    if (chars >= 1000) return `${(chars / 1000).toFixed(1)}k chars`;
    return `${chars} chars`;
}

// ─── Calendar ───
function prevMonth() {
    calendarMonth--;
    if (calendarMonth < 0) { calendarMonth = 11; calendarYear--; }
    renderCalendar();
}

function nextMonth() {
    calendarMonth++;
    if (calendarMonth > 11) { calendarMonth = 0; calendarYear++; }
    renderCalendar();
}

function renderCalendar() {
    const calendarGrid = document.getElementById('calendarGrid');
    const calMonthLabel = document.getElementById('calMonthLabel');

    const today = new Date();
    const todayStr = today.toDateString();

    const year = calendarYear;
    const month = calendarMonth;

    // Update month label
    const monthNames = ['January', 'February', 'March', 'April', 'May', 'June',
        'July', 'August', 'September', 'October', 'November', 'December'];
    calMonthLabel.textContent = `${monthNames[month]} ${year}`;

    // Group memories by date
    const memoriesByDate = {};
    memories.forEach(mem => {
        const date = new Date(mem.updated_at).toDateString();
        if (!memoriesByDate[date]) memoriesByDate[date] = [];
        memoriesByDate[date].push(mem);
    });

    const firstDay = new Date(year, month, 1).getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();

    // Day headers
    const dayNames = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];
    let html = dayNames.map(d => `<div class="calendar-day-header">${d}</div>`).join('');

    // Empty cells before first day
    for (let i = 0; i < firstDay; i++) {
        html += '<div class="calendar-day empty"></div>';
    }

    // Day cells
    for (let day = 1; day <= daysInMonth; day++) {
        const date = new Date(year, month, day);
        const dateStr = date.toDateString();
        const isToday = dateStr === todayStr;
        const dayMemories = memoriesByDate[dateStr] || [];

        const memoriesHTML = dayMemories
            .slice(0, 4)
            .map(m => `<div class="calendar-memory" onclick="viewMemory('${encodeKey(m.key)}')">${escapeHtml(m.title || m.key)}</div>`)
            .join('');

        html += `
            <div class="calendar-day${isToday ? ' today' : ''}">
                <div class="calendar-day-num">${day}</div>
                ${memoriesHTML}
            </div>`;
    }

    calendarGrid.innerHTML = html;
}

// ─── Filter ───
function filterMemories(query) {
    if (!query) {
        renderMemories(memories);
        updateMemoryCount(memories.length);
        return;
    }
    const filtered = memories.filter(mem =>
        mem.key.toLowerCase().includes(query) ||
        (mem.title && mem.title.toLowerCase().includes(query)) ||
        mem.content.toLowerCase().includes(query)
    );
    renderMemories(filtered);
    updateMemoryCount(filtered.length);
}

// ─── New Memory Modal ───
function openNewMemoryModal() {
    document.getElementById('newKey').value = '';
    document.getElementById('newTitle').value = '';
    document.getElementById('newContent').value = '';
    document.getElementById('newMemoryModal').style.display = 'block';
}

// ─── Save New Memory ───
async function saveNewMemory() {
    const key = document.getElementById('newKey').value.trim();
    const title = document.getElementById('newTitle').value.trim();
    const content = document.getElementById('newContent').value.trim();

    if (!key) { alert('Memory key is required'); return; }
    if (!content) { alert('Content is required'); return; }

    try {
        const response = await fetch('/api/memories', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ key, title, content, tags: [] })
        });
        const data = await response.json();
        if (data.success) { closeAllModals(); loadMemories(); }
        else alert('Error creating memory: ' + data.error);
    } catch (error) {
        console.error('Error creating memory:', error);
        alert('Error creating memory');
    }
}

// ─── View Memory ───
async function viewMemory(key) {
    try {
        const response = await fetch(`/api/memories/${encodeURIComponent(key)}`);
        const data = await response.json();
        if (data.success) {
            const mem = data.memory;
            document.getElementById('viewTitle').textContent = mem.title || mem.key;
            document.getElementById('viewKey').textContent = mem.key;
            document.getElementById('viewTimestamp').textContent = formatTimestamp(mem.updated_at);
            document.getElementById('viewContent').textContent = mem.content;
            document.getElementById('viewModal').style.display = 'block';
        }
    } catch (error) {
        console.error('Error viewing memory:', error);
    }
}

// ─── Edit Memory ───
function editMemory(key) {
    const mem = memories.find(m => m.key === key);
    if (!mem) return;
    currentKey = key;

    let content = mem.content;
    const logPattern = /\n\n---\n\*\*.+\*\*.*$/g;
    content = content.replace(logPattern, '').trim();

    document.getElementById('editTitle').value = mem.title || mem.key;
    document.getElementById('editContent').value = content;
    document.getElementById('editModal').style.display = 'block';
}

// ─── Save Edit ───
async function saveEdit() {
    if (!currentKey) return;
    const title = document.getElementById('editTitle').value;
    const content = document.getElementById('editContent').value;

    try {
        const response = await fetch(`/api/memories/${encodeURIComponent(currentKey)}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, content, tags: [], action: 'Manual Edit via WebUI' })
        });
        const data = await response.json();
        if (data.success) { closeAllModals(); loadMemories(); }
        else alert('Error saving memory: ' + data.error);
    } catch (error) {
        console.error('Error saving memory:', error);
        alert('Error saving memory');
    }
}

// ─── Delete Memory ───
function deleteMemory(key) {
    currentKey = key;
    const mem = memories.find(m => m.key === key);
    document.getElementById('deleteTitle').textContent = mem ? (mem.title || mem.key) : key;
    document.getElementById('deleteModal').style.display = 'block';
}

async function confirmDelete() {
    if (!currentKey) return;
    try {
        const response = await fetch(`/api/memories/${encodeURIComponent(currentKey)}`, { method: 'DELETE' });
        const data = await response.json();
        if (data.success) { closeAllModals(); loadMemories(); }
        else alert('Error deleting memory: ' + data.error);
    } catch (error) {
        console.error('Error deleting memory:', error);
        alert('Error deleting memory');
    }
}

// ─── Utilities ───
function closeAllModals() {
    document.querySelectorAll('.modal').forEach(m => m.style.display = 'none');
    currentKey = null;
}

function formatTimestamp(timestamp) {
    return new Date(timestamp).toLocaleString();
}

function escapeHtml(text) {
    if (!text) return '';
    const div = document.createElement('div');
    div.textContent = String(text);
    return div.innerHTML;
}

// Encode memory key safely for use in onclick attributes
function encodeKey(key) {
    return escapeHtml(key).replace(/'/g, '&#39;');
}
