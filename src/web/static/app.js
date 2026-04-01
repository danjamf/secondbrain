async function fetchStats() {
    try {
        const res = await fetch('/api/stats');
        const stats = await res.json();

        document.getElementById('total-memories').textContent = stats.total_memories;
        document.getElementById('today-count').textContent = stats.today_count;
        document.getElementById('conversation-count').textContent = stats.by_type.conversation || 0;
        document.getElementById('project-count').textContent = stats.by_type.project_note || 0;
        document.getElementById('decision-count').textContent = stats.by_type.decision || 0;
        document.getElementById('fact-count').textContent = stats.by_type.fact || 0;

        renderRecentList(stats.recent);
    } catch (err) {
        console.error('Failed to fetch stats:', err);
    }
}

async function fetchTags() {
    try {
        const res = await fetch('/api/tags');
        const tags = await res.json();
        renderTags(tags);
    } catch (err) {
        console.error('Failed to fetch tags:', err);
    }
}

function renderRecentList(memories) {
    const container = document.getElementById('recent-list');
    if (!memories || memories.length === 0) {
        container.innerHTML = '<p class="empty">No memories yet. Start adding some!</p>';
        return;
    }

    container.innerHTML = memories.map(m => `
        <div class="memory-item" data-id="${m.id}">
            <span class="memory-type type-${m.type}">${formatType(m.type)}</span>
            <span class="memory-title">${escapeHtml(m.title)}</span>
        </div>
    `).join('');

    container.querySelectorAll('.memory-item').forEach(item => {
        item.addEventListener('click', () => showMemoryDetail(item.dataset.id));
    });
}

function renderTags(tags) {
    const container = document.getElementById('tags-list');
    if (!tags || tags.length === 0) {
        container.innerHTML = '<p class="empty">No tags yet</p>';
        return;
    }

    container.innerHTML = tags.slice(0, 15).map(t => `
        <span class="tag" data-tag="${t.name}">
            ${escapeHtml(t.name)}<span class="tag-count">(${t.count})</span>
        </span>
    `).join('');

    container.querySelectorAll('.tag').forEach(tag => {
        tag.addEventListener('click', () => {
            document.getElementById('type-filter').value = '';
            document.getElementById('search-input').value = '';
            searchMemories({ tag: tag.dataset.tag });
        });
    });
}

async function searchMemories(params = {}) {
    const type = params.type || document.getElementById('type-filter').value;
    const search = params.search || document.getElementById('search-input').value;
    const tag = params.tag || '';

    const queryParams = new URLSearchParams();
    if (type) queryParams.set('type', type);
    if (search) queryParams.set('search', search);
    if (tag) queryParams.set('tag', tag);

    try {
        const res = await fetch('/api/memories?' + queryParams.toString());
        const memories = await res.json();
        renderBrowseList(memories);
    } catch (err) {
        console.error('Failed to search memories:', err);
    }
}

function renderBrowseList(memories) {
    const container = document.getElementById('browse-list');
    if (!memories || memories.length === 0) {
        container.innerHTML = '<p class="empty">No memories found</p>';
        return;
    }

    container.innerHTML = memories.map(m => `
        <div class="memory-item" data-id="${m.id}">
            <span class="memory-type type-${m.type}">${formatType(m.type)}</span>
            <span class="memory-title">${escapeHtml(m.title)}</span>
            <span class="memory-date">${formatDate(m.created_at)}</span>
        </div>
    `).join('');

    container.querySelectorAll('.memory-item').forEach(item => {
        item.addEventListener('click', () => showMemoryDetail(item.dataset.id));
    });
}

async function showMemoryDetail(id) {
    try {
        const res = await fetch(`/api/memories/${id}`);
        const memory = await res.json();

        const modal = document.createElement('div');
        modal.className = 'memory-detail';
        modal.innerHTML = `
            <div class="memory-detail-content">
                <div class="memory-detail-header">
                    <h3>${escapeHtml(memory.title)}</h3>
                    <button class="close-btn">&times;</button>
                </div>
                <div>
                    <span class="memory-type type-${memory.type}">${formatType(memory.type)}</span>
                </div>
                <div class="memory-detail-body">${escapeHtml(memory.content)}</div>
                <div class="memory-detail-meta">
                    ${memory.tags.length ? `Tags: ${memory.tags.join(', ')}<br>` : ''}
                    ${memory.source ? `Source: ${memory.source}<br>` : ''}
                    Created: ${formatDate(memory.created_at)}
                </div>
            </div>
        `;

        document.body.appendChild(modal);

        modal.querySelector('.close-btn').addEventListener('click', () => modal.remove());
        modal.addEventListener('click', (e) => {
            if (e.target === modal) modal.remove();
        });
    } catch (err) {
        console.error('Failed to fetch memory:', err);
    }
}

function formatType(type) {
    const labels = {
        conversation: 'Conversation',
        project_note: 'Project',
        decision: 'Decision',
        fact: 'Fact'
    };
    return labels[type] || type;
}

function formatDate(isoString) {
    const date = new Date(isoString);
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' });
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    fetchStats();
    fetchTags();

    document.getElementById('search-btn').addEventListener('click', () => searchMemories());
    document.getElementById('search-input').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') searchMemories();
    });
    document.getElementById('type-filter').addEventListener('change', () => searchMemories());
});
