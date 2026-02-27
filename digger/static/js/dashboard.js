// Digger Dashboard JavaScript

document.addEventListener('DOMContentLoaded', () => {
    const form = document.getElementById('searchForm');
    if (form) {
        form.addEventListener('submit', handleSearch);
    }
});

async function handleSearch(event) {
    event.preventDefault();

    const btn = document.getElementById('searchBtn');
    const status = document.getElementById('searchStatus');

    // Build request body
    const fields = ['name', 'email', 'username', 'phone', 'company', 'location', 'domain'];
    const body = {};
    let hasInput = false;

    for (const field of fields) {
        const value = document.getElementById(field).value.trim();
        if (value) {
            body[field] = value;
            hasInput = true;
        }
    }

    if (!hasInput) {
        showStatus('Please fill in at least one search field.', true);
        return;
    }

    // Disable button and show loading
    btn.disabled = true;
    btn.textContent = 'Searching...';
    showStatus('Searching across all data sources. This may take a moment...');

    try {
        const response = await fetch('/api/search', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body),
        });

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || 'Search failed');
        }

        const result = await response.json();
        showStatus(
            `Search complete! Found ${result.data_points} data points from ${result.sources_searched.length} sources. ` +
            'Refreshing page...'
        );

        // Refresh to show new profile
        setTimeout(() => window.location.reload(), 1500);

    } catch (error) {
        showStatus(`Error: ${error.message}`, true);
    } finally {
        btn.disabled = false;
        btn.textContent = 'Search All Sources';
    }
}

function showStatus(message, isError = false) {
    const status = document.getElementById('searchStatus');
    status.style.display = 'block';
    status.textContent = message;
    status.className = 'search-status' + (isError ? ' error' : '');
}

function filterProfiles() {
    const query = document.getElementById('filterInput').value.toLowerCase();
    const cards = document.querySelectorAll('.profile-card');

    cards.forEach(card => {
        const name = card.dataset.name || '';
        const id = card.dataset.id || '';
        const visible = name.includes(query) || id.includes(query);
        card.style.display = visible ? '' : 'none';
    });
}

async function deleteProfile(profileId) {
    if (!confirm('Are you sure you want to delete this profile?')) {
        return;
    }

    try {
        const response = await fetch(`/api/profiles/${profileId}`, {
            method: 'DELETE',
        });

        if (!response.ok) {
            throw new Error('Delete failed');
        }

        // Remove card from DOM
        const card = document.querySelector(`[data-id="${profileId}"]`);
        if (card) {
            card.style.opacity = '0';
            card.style.transform = 'scale(0.95)';
            setTimeout(() => card.remove(), 300);
        }

    } catch (error) {
        alert('Failed to delete profile: ' + error.message);
    }
}
