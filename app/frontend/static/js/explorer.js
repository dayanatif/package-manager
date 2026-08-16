/**
 * Web File Explorer - Frontend Engine (explorer.js)
 */

// App State
let state = {
    currentRelativePath: "repository1",
    currentDisplayName: "",
    folders: [],
    files: [],
    selectedItems: new Set(), // Set of relative paths
    activeInfoItem: null,      // Relative path of item shown in sidebar
    sortField: "name",
    sortAscending: true,
    searchActive: false,
    authRequired: false,
    activeTab: "repo1",
    currentRepositoryRoot: "repository1"
};

// Toast Notifications Helper
function showToast(message, type = 'info') {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    let icon = 'fa-circle-info';
    if (type === 'success') icon = 'fa-circle-check';
    if (type === 'error') icon = 'fa-circle-exclamation';
    
    toast.innerHTML = `
        <i class="fa-solid ${icon}"></i>
        <span>${message}</span>
    `;
    
    container.appendChild(toast);
    
    // Auto remove
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s cubic-bezier(0.16, 1, 0.3, 1) reverse';
        setTimeout(() => toast.remove(), 300);
    }, 3500);
}

// Initialise App
document.addEventListener('DOMContentLoaded', () => {
    checkAuthStatus();
    setupEventListeners();
    setupRouting();
    setupAdminConsoleListeners();
});

// Check Server Auth Status
async function checkAuthStatus() {
    try {
        const response = await fetch('/api/auth/status');
        const data = await response.json();
        state.authRequired = data.required;
        state.userRole = data.role || 'guest';
        state.username = data.username || '';
        state.storeId = data.store_id || '';
        
        const authOverlay = document.getElementById('auth-overlay');
        const btnLogout = document.getElementById('btn-logout');
        
        applyRolePermissions();
        
        if (data.required && !data.authenticated) {
            authOverlay.classList.remove('hidden');
            btnLogout.classList.add('hidden');
        } else {
            authOverlay.classList.add('hidden');
            if (data.required) btnLogout.classList.remove('hidden');
            loadCurrentPathFromUrl();
        }
    } catch (err) {
        showToast('Error checking server status', 'error');
    }
}

function applyRolePermissions() {
    const isStoreUser = state.userRole === 'store_user';
    
    // 1. Sidebar tab visibility
    const adminNavItems = [
        'btn-users-view',
        'btn-licenses-view',
        'btn-admin-view'
    ];
    adminNavItems.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            if (isStoreUser) {
                el.classList.add('hidden');
            } else {
                el.classList.remove('hidden');
            }
        }
    });
    
    // Hide administrative headers (MANAGEMENT section)
    document.querySelectorAll('.menu-category').forEach(el => {
        if (el.textContent.includes('MANAGEMENT')) {
            if (isStoreUser) el.classList.add('hidden');
            else el.classList.remove('hidden');
        }
    });

    // Make sure write action buttons in repository views are visible for store users
    const writeActions = [
        'btn-upload-trigger-header',
        'btn-new-folder-trigger-header',
        'btn-bulk-copy',
        'btn-bulk-move',
        'btn-bulk-delete',
        'btn-info-rename',
        'btn-info-move',
        'btn-info-copy'
    ];
    writeActions.forEach(id => {
        const el = document.getElementById(id);
        if (el) {
            el.classList.remove('hidden');
        }
    });
    
    const dropzone = document.getElementById('dropzone');
    if (dropzone) {
        dropzone.style.display = '';
    }
}

// Handle Login Form Submit
document.getElementById('auth-form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const username = document.getElementById('auth-username').value;
    const password = document.getElementById('auth-password').value;
    const errorEl = document.getElementById('auth-error');
    
    try {
        const response = await fetch('/api/auth/login', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ username, password })
        });
        
        if (response.ok) {
            document.getElementById('auth-overlay').classList.add('hidden');
            if (state.authRequired) {
                document.getElementById('btn-logout').classList.remove('hidden');
            }
            showToast('Access unlocked successfully', 'success');
            await checkAuthStatus();
        } else {
            errorEl.classList.remove('hidden');
        }
    } catch (err) {
        showToast('Failed to connect to authentication server', 'error');
    }
});

// Handle Logout
document.getElementById('btn-logout').addEventListener('click', async () => {
    try {
        const response = await fetch('/api/auth/logout', { method: 'POST' });
        if (response.ok) {
            showToast('Logged out', 'info');
            checkAuthStatus();
        }
    } catch (err) {
        showToast('Logout failed', 'error');
    }
});

// Setup routing (browser back/forward)
function setupRouting() {
    window.addEventListener('popstate', () => {
        loadCurrentPathFromUrl();
    });
}

function loadCurrentPathFromUrl() {
    const path = window.location.pathname;
    let relPath = "";
    if (path.startsWith('/folder/')) {
        relPath = decodeURIComponent(path.substring(8));
    }
    
    if (relPath.startsWith('repository2')) {
        state.activeTab = "repo2";
        state.currentRepositoryRoot = "repository2";
        state.currentRelativePath = relPath;
    } else {
        state.activeTab = "repo1";
        state.currentRepositoryRoot = "repository1";
        if (relPath.startsWith('repository1')) {
            state.currentRelativePath = relPath;
        } else {
            state.currentRelativePath = "repository1";
        }
    }
    
    switchTab(state.activeTab, false);
}

function navigateTo(relPath) {
    if (!relPath.startsWith(state.currentRepositoryRoot)) {
        relPath = state.currentRepositoryRoot;
    }
    
    state.currentRelativePath = relPath;
    state.selectedItems.clear();
    state.activeInfoItem = null;
    state.searchActive = false;
    document.getElementById('search-input').value = "";
    document.getElementById('btn-clear-search').classList.add('hidden');
    
    const url = `/folder/${encodeURIComponent(relPath)}`;
    window.history.pushState(null, "", url);
    fetchDirectory(relPath);
}

// Fetch directory list from server
async function fetchDirectory(relPath) {
    showLoadingState(true);
    try {
        const response = await fetch(`/api/list?path=${encodeURIComponent(relPath)}`);
        if (!response.ok) {
            const err = await response.json();
            throw new Error(err.error || 'Failed to fetch directory');
        }
        
        const data = await response.json();
        state.folders = data.folders;
        state.files = data.files;
        state.currentDisplayName = data.current_path;
        
        renderBreadcrumbs();
        renderFileList();
        renderStats(data.stats);
        renderSidebarFolderStats(data.stats);
    } catch (err) {
        showToast(err.message, 'error');
    } finally {
        showLoadingState(false);
    }
}

// Show/Hide Loading Row
function showLoadingState(isLoading) {
    const tbody = document.getElementById('file-list-tbody');
    if (isLoading) {
        tbody.innerHTML = `
            <tr>
                <td colspan="5" style="text-align: center; padding: 40px; color: var(--text-secondary);">
                    <i class="fa-solid fa-spinner fa-spin" style="font-size: 24px; margin-bottom: 12px; color: var(--color-primary);"></i>
                    <div>Loading files...</div>
                </td>
            </tr>
        `;
    }
}

// Render Breadcrumbs
function renderBreadcrumbs() {
    const container = document.getElementById('breadcrumbs');
    container.innerHTML = "";
    
    const rootLabel = state.currentRepositoryRoot === "repository1" ? "Repository 1 (B2)" : "Repository 2 (GCP)";
    
    // Virtual root link
    const rootSpan = document.createElement('span');
    rootSpan.className = "breadcrumb-item";
    rootSpan.innerHTML = `<i class="fa-solid fa-database" style="margin-right: 4px;"></i> ${rootLabel}`;
    rootSpan.addEventListener('click', () => navigateTo(state.currentRepositoryRoot));
    container.appendChild(rootSpan);
    
    // Sub-directories relative to currentRepositoryRoot
    const parts = state.currentRelativePath.split('/').filter(p => p !== "");
    
    // The first part is always 'repository1' or 'repository2'
    let currentAccumulatedRelative = state.currentRepositoryRoot;
    
    // Start index from 1 to skip the repo root name in display
    for (let i = 1; i < parts.length; i++) {
        const part = parts[i];
        
        const sep = document.createElement('span');
        sep.className = "breadcrumb-separator";
        sep.innerHTML = '<i class="fa-solid fa-angle-right"></i>';
        container.appendChild(sep);
        
        currentAccumulatedRelative += "/" + part;
        const pathState = currentAccumulatedRelative; // closure lock
        
        const span = document.createElement('span');
        span.className = "breadcrumb-item";
        span.textContent = part;
        
        if (i === parts.length - 1) {
            span.classList.add('active');
        } else {
            span.addEventListener('click', () => navigateTo(pathState));
        }
        
        container.appendChild(span);
    }
}

// Render File Table
function renderFileList() {
    const tbody = document.getElementById('file-list-tbody');
    tbody.innerHTML = "";
    
    // 1. Sort items
    sortItems();
    
    // 2. Add Parent (..) row if not at root
    if (state.currentRelativePath && !state.searchActive) {
        const tr = document.createElement('tr');
        tr.className = "file-row";
        tr.innerHTML = `
            <td></td>
            <td colspan="4" class="item-name-cell">
                <i class="fa-solid fa-arrow-turn-up fa-rotate-270 folder-icon"></i>
                <span>.. (Parent Directory)</span>
            </td>
        `;
        tr.addEventListener('click', () => {
            const parts = state.currentRelativePath.split('/');
            parts.pop();
            navigateTo(parts.join('/'));
        });
        tbody.appendChild(tr);
    }
    
    // 3. Render Folders
    if (state.folders.length === 0 && state.files.length === 0) {
        if (!state.currentRelativePath || state.searchActive) {
            tbody.innerHTML += `
                <tr>
                    <td colspan="5" style="text-align: center; padding: 40px; color: var(--text-muted);">
                        <i class="fa-regular fa-folder-open" style="font-size: 32px; margin-bottom: 12px;"></i>
                        <div>No files or folders found</div>
                    </td>
                </tr>
            `;
        }
        return;
    }
    
    state.folders.forEach(folderName => {
        const folderRelPath = state.currentRelativePath ? `${state.currentRelativePath}/${folderName}` : folderName;
        const isSelected = state.selectedItems.has(folderRelPath);
        
        const tr = document.createElement('tr');
        tr.className = `file-row ${isSelected ? 'selected' : ''}`;
        tr.dataset.path = folderRelPath;
        tr.dataset.type = "folder";
        
        const deleteFolderBtn = `<button class="btn-icon-only btn-delete-trigger btn-danger" data-path="${folderRelPath}" title="Delete"><i class="fa-solid fa-trash"></i></button>`;
        
        tr.innerHTML = `
            <td class="col-check" onclick="event.stopPropagation();">
                <input type="checkbox" class="styled-checkbox row-checkbox" data-path="${folderRelPath}" ${isSelected ? 'checked' : ''}>
            </td>
            <td class="item-name-cell">
                <i class="fa-solid fa-folder folder-icon"></i>
                <a href="#" class="folder-name-link">${folderName}</a>
            </td>
            <td class="col-size">-</td>
            <td class="col-modified">-</td>
            <td class="col-actions" onclick="event.stopPropagation();">
                <button class="btn-icon-only btn-info-trigger" data-path="${folderRelPath}" title="Details"><i class="fa-solid fa-circle-info"></i></button>
                ${deleteFolderBtn}
            </td>
        `;
        
        // Double-click or clicking link navigates
        tr.querySelector('.folder-name-link').addEventListener('click', (e) => {
            e.stopPropagation();
            navigateTo(folderRelPath);
        });
        
        tr.addEventListener('dblclick', () => navigateTo(folderRelPath));
        
        // Single click selects and shows sidebar info
        tr.addEventListener('click', () => selectRow(folderRelPath, tr));
        
        tbody.appendChild(tr);
    });
    
    // 4. Render Files
    state.files.forEach(file => {
        const isSelected = state.selectedItems.has(file.path);
        
        const tr = document.createElement('tr');
        tr.className = `file-row ${isSelected ? 'selected' : ''}`;
        tr.dataset.path = file.path;
        tr.dataset.type = "file";
        
        // Custom icons
        const iconClass = file.icon || "fa-file";
        
        // Actions list
        let viewButton = '';
        if (isTextFile(file.name) || isImageFile(file.name)) {
            viewButton = `<button class="btn-icon-only btn-view-trigger" data-path="${file.path}" title="View"><i class="fa-solid fa-eye"></i></button>`;
        }
        
        const deleteFileBtn = `<button class="btn-icon-only btn-delete-trigger btn-danger" data-path="${file.path}" title="Delete"><i class="fa-solid fa-trash"></i></button>`;
        
        tr.innerHTML = `
            <td class="col-check" onclick="event.stopPropagation();">
                <input type="checkbox" class="styled-checkbox row-checkbox" data-path="${file.path}" ${isSelected ? 'checked' : ''}>
            </td>
            <td class="item-name-cell">
                <i class="fa-solid ${iconClass} file-icon"></i>
                <span>${file.name}</span>
            </td>
            <td class="col-size">${file.size}</td>
            <td class="col-modified">${file.modified}</td>
            <td class="col-actions" onclick="event.stopPropagation();">
                ${viewButton}
                <a class="btn-icon-only" href="/download/${encodeURIComponent(file.path)}" title="Download"><i class="fa-solid fa-download"></i></a>
                ${deleteFileBtn}
            </td>
        `;
        
        tr.addEventListener('click', () => selectRow(file.path, tr));
        tr.addEventListener('dblclick', () => previewFile(file.path, file.name));
        
        tbody.appendChild(tr);
    });
    
    // Bind triggers in table actions
    tbody.querySelectorAll('.btn-info-trigger').forEach(btn => {
        btn.addEventListener('click', () => fetchAndShowInfo(btn.dataset.path));
    });
    tbody.querySelectorAll('.btn-delete-trigger').forEach(btn => {
        btn.addEventListener('click', () => confirmDelete([btn.dataset.path]));
    });
    tbody.querySelectorAll('.btn-view-trigger').forEach(btn => {
        btn.addEventListener('click', () => {
            const row = btn.closest('tr');
            const fname = row.querySelector('.item-name-cell span').textContent;
            previewFile(btn.dataset.path, fname);
        });
    });
    
    // Bind checkbox actions
    tbody.querySelectorAll('.row-checkbox').forEach(cb => {
        cb.addEventListener('change', () => {
            const p = cb.dataset.path;
            const tr = cb.closest('tr');
            if (cb.checked) {
                state.selectedItems.add(p);
                tr.classList.add('selected');
            } else {
                state.selectedItems.delete(p);
                tr.classList.remove('selected');
            }
            updateMultiSelectBar();
        });
    });
    
    updateMultiSelectBar();
}

// Select a row (updating details pane)
function selectRow(path, rowEl) {
    // Clear other selections unless Ctrl is pressed
    // For simplicity, standard click selects single row in state
    const cb = rowEl.querySelector('.row-checkbox');
    if (cb) {
        // Toggle selected state
        const wasSelected = state.selectedItems.has(path);
        
        // Remove selection from all if not doing bulk selection via checkbox directly
        // Just selecting this row for details sidebar
        document.querySelectorAll('.file-row').forEach(row => {
            row.classList.remove('selected');
            const rowCb = row.querySelector('.row-checkbox');
            if (rowCb) rowCb.checked = false;
        });
        state.selectedItems.clear();
        
        state.selectedItems.add(path);
        rowEl.classList.add('selected');
        cb.checked = true;
    }
    
    state.activeInfoItem = path;
    fetchAndShowInfo(path);
    updateMultiSelectBar();
}

// Fetch Detailed Info of Item & Display in Sidebar
async function fetchAndShowInfo(relPath) {
    const body = document.getElementById('info-body');
    const actions = document.getElementById('info-actions');
    const title = document.getElementById('info-title');
    
    body.innerHTML = `
        <div style="text-align: center; padding: 20px; color: var(--text-secondary);">
            <i class="fa-solid fa-circle-notch fa-spin" style="font-size: 20px; color: var(--color-primary); margin-bottom: 8px;"></i>
            <div>Loading info...</div>
        </div>
    `;
    
    try {
        const response = await fetch(`/api/info?path=${encodeURIComponent(relPath)}`);
        if (!response.ok) throw new Error('Info fetch failed');
        
        const data = await response.json();
        title.textContent = data.is_dir ? "Directory Details" : "File Details";
        
        // Build properties
        const heroClass = data.is_dir ? 'details-hero folder' : 'details-hero file';
        const heroIcon = data.is_dir ? 'fa-folder' : (data.icon || 'fa-file');
        
        let md5Row = "";
        if (!data.is_dir) {
            md5Row = `
                <div class="details-item">
                    <span class="details-label">MD5 Hash</span>
                    <span class="details-val code">${data.hash || 'Calculating...'}</span>
                </div>
            `;
        }
        
        // Special zip extract option
        const btnExtract = document.getElementById('btn-info-extract');
        if (data.name.endsWith('.zip')) {
            btnExtract.classList.remove('hidden');
        } else {
            btnExtract.classList.add('hidden');
        }
        
        // Set actions visibility
        actions.classList.remove('hidden');
        
        body.innerHTML = `
            <div class="${heroClass}">
                <i class="fa-solid ${heroIcon}"></i>
                <div class="details-name">${data.name}</div>
            </div>
            <div class="details-list">
                <div class="details-item">
                    <span class="details-label">Location</span>
                    <span class="details-val">${data.path}</span>
                </div>
                <div class="details-item">
                    <span class="details-label">Size</span>
                    <span class="details-val">${data.size_human} (${data.size_bytes.toLocaleString()} bytes)</span>
                </div>
                <div class="details-item">
                    <span class="details-label">Modified</span>
                    <span class="details-val">${data.modified}</span>
                </div>
                <div class="details-item">
                    <span class="details-label">Created</span>
                    <span class="details-val">${data.created}</span>
                </div>
                <div class="details-item">
                    <span class="details-label">Permissions</span>
                    <span class="details-val code">${data.permissions}</span>
                </div>
                <div class="details-item">
                    <span class="details-label">MIME Type</span>
                    <span class="details-val">${data.type}</span>
                </div>
                ${md5Row}
            </div>
        `;
        
        // Configure Sidebar Action buttons
        document.getElementById('btn-info-download').onclick = () => {
            window.location.href = `/download/${encodeURIComponent(relPath)}`;
        };
        document.getElementById('btn-info-rename').onclick = () => {
            promptRename(relPath, data.name);
        };
        document.getElementById('btn-info-copy-path').onclick = () => {
            navigator.clipboard.writeText(data.path);
            showToast('Path copied to clipboard', 'success');
        };
        document.getElementById('btn-info-move').onclick = () => {
            triggerCopyMove([relPath], 'move');
        };
        document.getElementById('btn-info-copy').onclick = () => {
            triggerCopyMove([relPath], 'copy');
        };
        document.getElementById('btn-info-delete').onclick = () => {
            confirmDelete([relPath]);
        };
        btnExtract.onclick = () => {
            extractZipArchive(relPath);
        };
        
    } catch (err) {
        body.innerHTML = `<div class="text-danger">Failed to load detailed properties.</div>`;
        actions.classList.add('hidden');
    }
}

// Show standard folder stats in sidebar if nothing selected
function renderSidebarFolderStats(stats) {
    if (state.activeInfoItem) return;
    
    const body = document.getElementById('info-body');
    const actions = document.getElementById('info-actions');
    const title = document.getElementById('info-title');
    
    title.textContent = "Directory Info";
    actions.classList.add('hidden');
    
    body.innerHTML = `
        <div class="details-hero folder">
            <i class="fa-solid fa-folder-closed"></i>
            <div class="details-name">${state.currentDisplayName}</div>
        </div>
        <div class="details-list">
            <div class="details-item">
                <span class="details-label">Contents</span>
                <span class="details-val">${stats.total_items} items total</span>
            </div>
            <div class="details-item">
                <span class="details-label">Folders Count</span>
                <span class="details-val">${stats.folders_count} subfolders</span>
            </div>
            <div class="details-item">
                <span class="details-label">Directory Size</span>
                <span class="details-val">${stats.total_size} used</span>
            </div>
        </div>
    `;
}

// Update Bottom Status Stats
function renderStats(stats) {
    const statsContainer = document.getElementById('stats-info');
    statsContainer.innerHTML = `
        <span>Total: <strong>${stats.total_items}</strong> items</span>
        <span class="divider">|</span>
        <span>Size: <strong>${stats.total_size}</strong> used</span>
        <span class="divider">|</span>
        <span>Folders: <strong>${stats.folders_count}</strong></span>
    `;
}

// Sorting logic
function sortItems() {
    const f = state.sortField;
    const asc = state.sortAscending;
    
    if (f === 'name') {
        state.folders.sort((a, b) => asc ? a.localeCompare(b) : b.localeCompare(a));
        state.files.sort((a, b) => asc ? a.name.localeCompare(b.name) : b.name.localeCompare(a.name));
    } else if (f === 'size') {
        // Folders don't have size, keep alphabetical order
        state.files.sort((a, b) => asc ? a.size_bytes - b.size_bytes : b.size_bytes - a.size_bytes);
    } else if (f === 'modified') {
        state.files.sort((a, b) => {
            const dateA = new Date(a.modified);
            const dateB = new Date(b.modified);
            return asc ? dateA - dateB : dateB - dateA;
        });
    }
}

// Setup Event Listeners
function setupEventListeners() {
    // Toggle Password Visibility
    const togglePassword = document.getElementById('toggle-password');
    const passwordInput = document.getElementById('auth-password');
    if (togglePassword && passwordInput) {
        togglePassword.addEventListener('click', () => {
            const isPassword = passwordInput.getAttribute('type') === 'password';
            passwordInput.setAttribute('type', isPassword ? 'text' : 'password');
            togglePassword.classList.toggle('fa-eye');
            togglePassword.classList.toggle('fa-eye-slash');
        });
    }

    // Sidebar Navigation Click Binding
    const sidebarTabs = ['repo1', 'repo2', 'packages', 'users', 'licenses', 'admin'];
    sidebarTabs.forEach(tab => {
        const btn = document.getElementById(`btn-${tab}-view`);
        if (btn) {
            btn.addEventListener('click', (e) => {
                e.preventDefault();
                switchTab(tab);
            });
        }
    });
    
    // Refresh button
    document.getElementById('btn-refresh').addEventListener('click', () => {
        if (state.searchActive) {
            performSearch(document.getElementById('search-input').value);
        } else {
            fetchDirectory(state.currentRelativePath);
        }
        showToast('Refreshing...', 'info');
    });
    
    // Search Functionality
    const searchInput = document.getElementById('search-input');
    const btnClearSearch = document.getElementById('btn-clear-search');
    
    let searchTimeout = null;
    searchInput.addEventListener('input', (e) => {
        const query = e.target.value.trim();
        if (query.length > 0) {
            btnClearSearch.classList.remove('hidden');
        } else {
            btnClearSearch.classList.add('hidden');
        }
        
        clearTimeout(searchTimeout);
        searchTimeout = setTimeout(() => {
            if (query.length > 1) {
                state.searchActive = true;
                performSearch(query);
            } else if (query.length === 0) {
                state.searchActive = false;
                fetchDirectory(state.currentRelativePath);
            }
        }, 400);
    });
    
    btnClearSearch.addEventListener('click', () => {
        searchInput.value = "";
        btnClearSearch.classList.add('hidden');
        state.searchActive = false;
        fetchDirectory(state.currentRelativePath);
    });
    
    // Select All Checkbox logic
    document.getElementById('select-all-checkbox').addEventListener('change', (e) => {
        const checked = e.target.checked;
        const checkBoxes = document.querySelectorAll('.row-checkbox');
        
        checkBoxes.forEach(cb => {
            cb.checked = checked;
            const p = cb.dataset.path;
            const tr = cb.closest('tr');
            if (checked) {
                state.selectedItems.add(p);
                tr.classList.add('selected');
            } else {
                state.selectedItems.delete(p);
                tr.classList.remove('selected');
            }
        });
        updateMultiSelectBar();
    });
    
    // Table Sorting Headers
    document.querySelectorAll('.file-table th.sortable').forEach(th => {
        th.addEventListener('click', () => {
            const field = th.dataset.sort;
            if (state.sortField === field) {
                state.sortAscending = !state.sortAscending;
            } else {
                state.sortField = field;
                state.sortAscending = true;
            }
            
            // Update icons
            document.querySelectorAll('.file-table th.sortable i').forEach(icon => {
                icon.className = "fa-solid fa-sort";
            });
            const currentIcon = th.querySelector('i');
            currentIcon.className = state.sortAscending ? "fa-solid fa-sort-up" : "fa-solid fa-sort-down";
            
            renderFileList();
        });
    });
    
    // Modals Close button hooks
    document.querySelectorAll('.close-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            closeModal(btn.dataset.modal);
        });
    });
    
    // New Folder Trigger
    document.getElementById('btn-new-folder-trigger-header').addEventListener('click', (e) => {
        e.preventDefault();
        openInputModal('New Folder', 'Folder Name', '', 'Submit', async (name) => {
            try {
                const response = await fetch('/api/create_folder', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        parent_path: state.currentRelativePath,
                        folder_name: name
                    })
                });
                const data = await response.json();
                if (!response.ok) throw new Error(data.error || 'Failed to create folder');
                
                showToast(`Folder "${name}" created`, 'success');
                fetchDirectory(state.currentRelativePath);
                return true;
            } catch (err) {
                showInputModalError(err.message);
                return false;
            }
        });
    });
    
    // Native File Upload button triggering
    const nativeFile = document.getElementById('native-file-input');
    document.getElementById('btn-upload-trigger-header').addEventListener('click', (e) => {
        e.preventDefault();
        nativeFile.click();
    });
    
    nativeFile.addEventListener('change', () => {
        if (nativeFile.files.length > 0) {
            handleFileUpload(nativeFile.files);
            nativeFile.value = ""; // Reset
        }
    });
    
    // Drag & drop file uploads
    const dropzone = document.getElementById('dropzone');
    const dragTarget = document.querySelector('.browser-pane');
    
    dragTarget.addEventListener('dragenter', (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    });
    
    dropzone.addEventListener('dragleave', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
    });
    
    dragTarget.addEventListener('dragover', (e) => {
        e.preventDefault();
    });
    
    dragTarget.addEventListener('drop', (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
        if (e.dataTransfer.files.length > 0) {
            handleFileUpload(e.dataTransfer.files);
        }
    });
    
    // Bulk operation buttons triggers
    document.getElementById('btn-bulk-delete').addEventListener('click', () => {
        confirmDelete(Array.from(state.selectedItems));
    });
    
    document.getElementById('btn-bulk-download').addEventListener('click', () => {
        triggerBulkDownload(Array.from(state.selectedItems));
    });
    
    document.getElementById('btn-bulk-compress').addEventListener('click', () => {
        triggerBulkCompress(Array.from(state.selectedItems));
    });
    
    document.getElementById('btn-bulk-copy').addEventListener('click', () => {
        triggerCopyMove(Array.from(state.selectedItems), 'copy');
    });
    
    document.getElementById('btn-bulk-move').addEventListener('click', () => {
        triggerCopyMove(Array.from(state.selectedItems), 'move');
    });
}

// Show/Hide Multi Select Bar
function updateMultiSelectBar() {
    const bar = document.getElementById('multi-select-bar');
    const stats = document.getElementById('stats-info');
    const selCount = document.getElementById('selected-count');
    const allCheckbox = document.getElementById('select-all-checkbox');
    
    const count = state.selectedItems.size;
    
    if (count > 0) {
        bar.classList.remove('hidden');
        stats.classList.add('hidden');
        selCount.textContent = `${count} item${count > 1 ? 's' : ''} selected`;
        
        // If all items are selected
        const totalRows = document.querySelectorAll('.row-checkbox').length;
        allCheckbox.checked = (count === totalRows);
    } else {
        bar.classList.add('hidden');
        stats.classList.remove('hidden');
        allCheckbox.checked = false;
    }
}

// Search Logic
async function performSearch(query) {
    const tbody = document.getElementById('file-list-tbody');
    tbody.innerHTML = `
        <tr>
            <td colspan="5" style="text-align: center; padding: 40px; color: var(--text-secondary);">
                <i class="fa-solid fa-magnifying-glass fa-pulse" style="font-size: 24px; margin-bottom: 12px; color: var(--color-primary);"></i>
                <div>Searching files...</div>
            </td>
        </tr>
    `;
    
    try {
        const response = await fetch(`/api/search?q=${encodeURIComponent(query)}&path=${encodeURIComponent(state.currentRelativePath)}`);
        if (!response.ok) throw new Error('Search failed');
        
        const data = await response.json();
        
        tbody.innerHTML = "";
        
        if (data.folders.length === 0 && data.files.length === 0) {
            tbody.innerHTML = `
                <tr>
                    <td colspan="5" style="text-align: center; padding: 40px; color: var(--text-muted);">
                        <i class="fa-regular fa-face-frown" style="font-size: 32px; margin-bottom: 12px;"></i>
                        <div>No matches found for "${query}"</div>
                    </td>
                </tr>
            `;
            return;
        }
        
        // Render search folders
        data.folders.forEach(folder => {
            const tr = document.createElement('tr');
            tr.className = "file-row";
            tr.innerHTML = `
                <td class="col-check" onclick="event.stopPropagation();">
                    <input type="checkbox" class="styled-checkbox row-checkbox" data-path="${folder.path}">
                </td>
                <td class="item-name-cell">
                    <i class="fa-solid fa-folder folder-icon"></i>
                    <div>
                        <div class="folder-name-link">${folder.name}</div>
                        <small style="color: var(--text-muted); font-size:11px;">${folder.display_path}</small>
                    </div>
                </td>
                <td class="col-size">-</td>
                <td class="col-modified">-</td>
                <td class="col-actions" onclick="event.stopPropagation();">
                    <button class="btn-icon-only btn-info-trigger" data-path="${folder.path}"><i class="fa-solid fa-circle-info"></i></button>
                </td>
            `;
            
            tr.querySelector('.folder-name-link').addEventListener('click', (e) => {
                e.stopPropagation();
                navigateTo(folder.path);
            });
            tr.addEventListener('dblclick', () => navigateTo(folder.path));
            tr.addEventListener('click', () => selectRow(folder.path, tr));
            tbody.appendChild(tr);
        });
        
        // Render search files
        data.files.forEach(file => {
            const tr = document.createElement('tr');
            tr.className = "file-row";
            tr.innerHTML = `
                <td class="col-check" onclick="event.stopPropagation();">
                    <input type="checkbox" class="styled-checkbox row-checkbox" data-path="${file.path}">
                </td>
                <td class="item-name-cell">
                    <i class="fa-solid ${file.icon || 'fa-file'} file-icon"></i>
                    <div>
                        <div>${file.name}</div>
                        <small style="color: var(--text-muted); font-size:11px;">${file.display_path}</small>
                    </div>
                </td>
                <td class="col-size">${file.size}</td>
                <td class="col-modified">${file.modified}</td>
                <td class="col-actions" onclick="event.stopPropagation();">
                    <a class="btn-icon-only" href="/download/${encodeURIComponent(file.path)}"><i class="fa-solid fa-download"></i></a>
                </td>
            `;
            tr.addEventListener('click', () => selectRow(file.path, tr));
            tr.addEventListener('dblclick', () => previewFile(file.path, file.name));
            tbody.appendChild(tr);
        });
        
        // Rebind info buttons for search elements
        tbody.querySelectorAll('.btn-info-trigger').forEach(btn => {
            btn.addEventListener('click', () => fetchAndShowInfo(btn.dataset.path));
        });
        
        tbody.querySelectorAll('.row-checkbox').forEach(cb => {
            cb.addEventListener('change', () => {
                const p = cb.dataset.path;
                const tr = cb.closest('tr');
                if (cb.checked) {
                    state.selectedItems.add(p);
                    tr.classList.add('selected');
                } else {
                    state.selectedItems.delete(p);
                    tr.classList.remove('selected');
                }
                updateMultiSelectBar();
            });
        });
        
        // Show status stats with search details
        const totalSearchMatches = data.folders.length + data.files.length;
        document.getElementById('stats-info').innerHTML = `
            <span>Search Results: <strong>${totalSearchMatches}</strong> matches found.</span>
        `;
    } catch (err) {
        showToast('Search query failed', 'error');
    }
}

// File Upload Logic
async function handleFileUpload(files) {
    showToast(`Uploading ${files.length} file(s)...`, 'info');
    
    for (let i = 0; i < files.length; i++) {
        const formData = new FormData();
        formData.append('path', state.currentRelativePath);
        formData.append('file', files[i]);
        
        try {
            const response = await fetch('/api/upload', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            
            if (!response.ok) throw new Error(data.error || 'Upload failed');
            
            showToast(`Uploaded: ${files[i].name}`, 'success');
        } catch (err) {
            showToast(`Failed uploading ${files[i].name}: ${err.message}`, 'error');
        }
    }
    
    fetchDirectory(state.currentRelativePath);
}

// Prompt Rename Item
function promptRename(relPath, oldName) {
    openInputModal('Rename File/Folder', 'New Name', oldName, 'Rename', async (newName) => {
        if (!newName || newName === oldName) return true;
        try {
            const response = await fetch('/api/rename', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ path: relPath, new_name: newName })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Failed to rename');
            
            showToast('Rename successful', 'success');
            fetchDirectory(state.currentRelativePath);
            return true;
        } catch (err) {
            showInputModalError(err.message);
            return false;
        }
    });
}

let pendingDeleteAction = null;

function promptPinDelete(type, payload) {
    pendingDeleteAction = { type, payload };
    const pinInput = document.getElementById('delete-approval-pin');
    const pinErr = document.getElementById('delete-pin-error');
    if (pinInput) pinInput.value = '';
    if (pinErr) pinErr.classList.add('hidden');
    openModal('modal-delete-pin');
}

// Delete Confirmation & Execution with PIN approval
function confirmDelete(paths) {
    if (!paths || paths.length === 0) return;
    promptPinDelete('file', paths);
}

async function deleteItems(paths, pin) {
    const response = await fetch('/api/delete', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ paths, pin })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Delete failed');
    
    showToast(`Successfully deleted ${paths.length} item(s)`, 'success');
    
    paths.forEach(p => state.selectedItems.delete(p));
    state.activeInfoItem = null;
    
    fetchDirectory(state.currentRelativePath);
}

// ZIP Compression Trigger
function triggerBulkCompress(paths) {
    if (paths.length === 0) return;
    openInputModal('Zip Compression', 'Archive Filename (e.g. archive.zip)', 'archive.zip', 'Compress', async (zipName) => {
        try {
            const response = await fetch('/api/compress', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    paths,
                    archive_name: zipName,
                    parent_path: state.currentRelativePath
                })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Compression failed');
            
            showToast(`Compressed into ${zipName}`, 'success');
            fetchDirectory(state.currentRelativePath);
            return true;
        } catch (err) {
            showInputModalError(err.message);
            return false;
        }
    });
}

// Extract Zip Archive
async function extractZipArchive(relPath) {
    showToast('Extracting ZIP archive...', 'info');
    try {
        const response = await fetch('/api/extract', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                archive_path: relPath,
                extract_to: state.currentRelativePath
            })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Extraction failed');
        
        showToast('Archive extracted successfully', 'success');
        fetchDirectory(state.currentRelativePath);
    } catch (err) {
        showToast(err.message, 'error');
    }
}

// Download Selected Items as a single Zip file
async function triggerBulkDownload(paths) {
    if (paths.length === 0) return;
    if (paths.length === 1 && !paths[0].includes('.')) {
        // If it's a folder, we must zip it first
    } else if (paths.length === 1) {
        // Single file, download directly
        window.location.href = `/download/${encodeURIComponent(paths[0])}`;
        return;
    }
    
    showToast('Preparing download package (Zipping selected items)...', 'info');
    
    try {
        const tempZipName = `bulk_download_${Math.floor(Date.now() / 1000)}.zip`;
        const compressResponse = await fetch('/api/compress', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({
                paths,
                archive_name: tempZipName,
                parent_path: state.currentRelativePath
            })
        });
        const data = await compressResponse.json();
        if (!compressResponse.ok) throw new Error(data.error || 'Compression failed');
        
        // Navigate download trigger
        const zipRelPath = data.new_path;
        window.location.href = `/download/${encodeURIComponent(zipRelPath)}`;
        
        // Delete the temporary file on server after a slight delay
        setTimeout(async () => {
            try {
                await fetch('/api/delete', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({ paths: [zipRelPath] })
                });
                fetchDirectory(state.currentRelativePath);
            } catch (e) {}
        }, 6000);
        
    } catch (err) {
        showToast(`Failed to package items: ${err.message}`, 'error');
    }
}

// File Previews (Modals Triggering)
function previewFile(relPath, filename) {
    if (isTextFile(filename)) {
        openTextViewer(relPath, filename);
    } else if (isImageFile(filename)) {
        openImageViewer(relPath, filename);
    }
}

// Text File Viewer and Editor
async function openTextViewer(relPath, filename) {
    const modal = document.getElementById('modal-text-viewer');
    const title = document.getElementById('text-viewer-filename');
    const textarea = document.getElementById('text-editor-textarea');
    const status = document.getElementById('editor-status');
    const btnEdit = document.getElementById('btn-text-edit-toggle');
    const btnSave = document.getElementById('btn-text-save');
    const btnDownload = document.getElementById('btn-text-download');
    const btnClose = document.getElementById('btn-text-close');
    
    title.innerHTML = `<i class="fa-solid fa-file-lines"></i> ${filename}`;
    textarea.value = "Loading file content...";
    textarea.readOnly = true;
    
    status.textContent = "Viewing mode";
    btnEdit.classList.remove('hidden');
    btnSave.classList.add('hidden');
    
    openModal('modal-text-viewer');
    
    try {
        const response = await fetch(`/view/${encodeURIComponent(relPath)}`);
        if (!response.ok) throw new Error('Could not load text content');
        const text = await response.text();
        textarea.value = text;
        
        // Save triggers
        btnSave.onclick = async () => {
            status.textContent = "Saving...";
            try {
                const saveRes = await fetch('/api/save_file', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({
                        path: relPath,
                        content: textarea.value
                    })
                });
                const saveVal = await saveRes.json();
                if (!saveRes.ok) throw new Error(saveVal.error || 'Failed to save');
                
                showToast('File saved successfully', 'success');
                textarea.readOnly = true;
                btnEdit.classList.remove('hidden');
                btnSave.classList.add('hidden');
                status.textContent = "Viewing mode";
                fetchDirectory(state.currentRelativePath);
            } catch (err) {
                showToast(err.message, 'error');
                status.textContent = "Error saving";
            }
        };
        
        btnEdit.onclick = () => {
            textarea.readOnly = false;
            textarea.focus();
            btnEdit.classList.add('hidden');
            btnSave.classList.remove('hidden');
            status.textContent = "Editing mode (unsaved)";
        };
        
        btnDownload.onclick = () => {
            window.location.href = `/download/${encodeURIComponent(relPath)}`;
        };
        
        btnClose.onclick = () => {
            closeModal('modal-text-viewer');
        };
        
    } catch (err) {
        textarea.value = `Error loading file: ${err.message}`;
        btnEdit.classList.add('hidden');
    }
}

// Image Viewer Modal
function openImageViewer(relPath, filename) {
    const img = document.getElementById('image-viewer-img');
    const title = document.getElementById('image-viewer-filename');
    const meta = document.getElementById('image-meta');
    
    title.innerHTML = `<i class="fa-solid fa-file-image"></i> ${filename}`;
    img.src = "";
    
    meta.textContent = "Loading image properties...";
    
    openModal('modal-image-viewer');
    
    // Set actual image source (Flask /view/ resolves it safely)
    img.src = `/view/${encodeURIComponent(relPath)}`;
    
    img.onload = () => {
        meta.textContent = `Dimensions: ${img.naturalWidth} x ${img.naturalHeight} | Format: ${filename.split('.').pop().toUpperCase()}`;
    };
    
    img.onerror = () => {
        meta.textContent = "Error loading image file preview";
    };
    
    document.getElementById('btn-image-download').onclick = () => {
        window.location.href = `/download/${encodeURIComponent(relPath)}`;
    };
    
    document.getElementById('btn-image-delete').onclick = () => {
        closeModal('modal-image-viewer');
        confirmDelete([relPath]);
    };
    
    document.getElementById('btn-image-close').onclick = () => {
        closeModal('modal-image-viewer');
    };
}

// Destination Selector (Copy & Move operations)
let selectedDest = "";

function triggerCopyMove(paths, operationType) {
    const listContainer = document.getElementById('dest-folder-tree');
    const confirmBtn = document.getElementById('btn-dest-confirm');
    const cancelBtn = document.getElementById('btn-dest-cancel');
    
    selectedDest = "";
    document.getElementById('selected-dest-path').textContent = "/ (Root)";
    
    openModal('modal-dest-selector');
    
    // Render directory tree list
    renderDestFolderTree("");
    
    confirmBtn.onclick = async () => {
        // Trigger action
        showToast(`${operationType === 'copy' ? 'Copying' : 'Moving'} items...`, 'info');
        
        try {
            const apiEndpoint = operationType === 'copy' ? '/api/copy' : '/api/move';
            const response = await fetch(apiEndpoint, {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    paths,
                    dst_folder: selectedDest
                })
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Operation failed');
            
            showToast(`Operation completed successfully`, 'success');
            closeModal('modal-dest-selector');
            
            // Clear select set
            paths.forEach(p => state.selectedItems.delete(p));
            state.activeInfoItem = null;
            
            fetchDirectory(state.currentRelativePath);
        } catch (err) {
            showToast(err.message, 'error');
        }
    };
    
    cancelBtn.onclick = () => {
        closeModal('modal-dest-selector');
    };
}

// Recursively load folder list in modal target selector
async function renderDestFolderTree(basePath) {
    const listContainer = document.getElementById('dest-folder-tree');
    listContainer.innerHTML = `<div style="padding: 10px;"><i class="fa-solid fa-circle-notch fa-spin"></i> Reading folders...</div>`;
    
    try {
        const response = await fetch(`/api/list?path=${encodeURIComponent(basePath)}`);
        if (!response.ok) throw new Error('List failed');
        const data = await response.json();
        
        listContainer.innerHTML = "";
        
        // Add root option
        const rootDiv = document.createElement('div');
        rootDiv.className = `tree-folder-item ${selectedDest === "" ? 'selected' : ''}`;
        rootDiv.innerHTML = `<i class="fa-solid fa-house"></i> <span>/ (Root)</span>`;
        rootDiv.onclick = () => {
            selectedDest = "";
            document.getElementById('selected-dest-path').textContent = "/ (Root)";
            document.querySelectorAll('.tree-folder-item').forEach(el => el.classList.remove('selected'));
            rootDiv.classList.add('selected');
        };
        listContainer.appendChild(rootDiv);
        
        // Render subfolders of CURRENT folder first
        // If we want a simple view, we render subfolders of base path
        data.folders.forEach(folderName => {
            const relF = basePath ? `${basePath}/${folderName}` : folderName;
            
            const div = document.createElement('div');
            div.className = `tree-folder-item ${selectedDest === relF ? 'selected' : ''}`;
            div.innerHTML = `<i class="fa-solid fa-folder"></i> <span>${relF}</span>`;
            
            div.onclick = () => {
                selectedDest = relF;
                document.getElementById('selected-dest-path').textContent = relF;
                document.querySelectorAll('.tree-folder-item').forEach(el => el.classList.remove('selected'));
                div.classList.add('selected');
            };
            listContainer.appendChild(div);
        });
        
    } catch (e) {
        listContainer.innerHTML = `<div class="text-danger">Failed to load folders directory.</div>`;
    }
}

// Modal System Helper Utilities
function openModal(id) {
    document.getElementById(id).classList.add('open');
}

function closeModal(id) {
    document.getElementById(id).classList.remove('open');
}

// Input Dialog Modal
let activeInputSubmitCallback = null;

function openInputModal(title, label, val, submitText, callback) {
    document.getElementById('input-modal-title').textContent = title;
    document.getElementById('input-modal-label').textContent = label;
    
    const input = document.getElementById('generic-input');
    input.value = val;
    
    const btnSubmit = document.getElementById('btn-input-submit');
    btnSubmit.textContent = submitText;
    
    document.getElementById('input-modal-error').classList.add('hidden');
    openModal('modal-input');
    
    input.focus();
    input.select();
    
    activeInputSubmitCallback = callback;
    
    btnSubmit.onclick = async () => {
        const value = input.value.trim();
        if (activeInputSubmitCallback) {
            const success = await activeInputSubmitCallback(value);
            if (success) {
                closeModal('modal-input');
            }
        }
    };
    
    document.getElementById('btn-input-cancel').onclick = () => {
        closeModal('modal-input');
    };
}

function showInputModalError(msg) {
    const errorEl = document.getElementById('input-modal-error');
    errorEl.textContent = msg;
    errorEl.classList.remove('hidden');
}

// Helper: check file extensions
function isTextFile(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    return ['txt', 'md', 'markdown', 'json', 'js', 'css', 'py', 'html', 'log', 'ini', 'xml', 'yaml', 'yml', 'sql'].includes(ext);
}

function isImageFile(filename) {
    const ext = filename.split('.').pop().toLowerCase();
    return ['jpg', 'jpeg', 'png', 'gif', 'svg', 'webp', 'bmp', 'ico'].includes(ext);
}

// =============================================================================
// Edge Package Manager Administration Tab Controls
// =============================================================================

// Tab switching manager
function switchTab(tabName, shouldPushState = true) {
    state.activeTab = tabName;
    
    // 1. Update navigation active state
    document.querySelectorAll('.sidebar-nav .nav-item').forEach(el => {
        el.classList.remove('active');
    });
    
    const activeBtn = document.getElementById(`btn-${tabName}-view`);
    if (activeBtn) {
        activeBtn.classList.add('active');
    }
    
    // 2. Hide all main content areas
    const contentContainers = [
        'file-explorer-view-container',
        'view-packages-container',
        'view-users-container',
        'view-licenses-container',
        'view-admin-container'
    ];
    contentContainers.forEach(id => {
        const el = document.getElementById(id);
        if (el) el.classList.add('hidden');
    });
    
    const locBar = document.querySelector('.location-bar');
    const searchCont = document.querySelector('.search-container');
    const actGroup = document.querySelector('.actions-group');
    
    if (tabName === 'repo1' || tabName === 'repo2') {
        // Show file browser components
        const explorerContainer = document.getElementById('file-explorer-view-container');
        if (explorerContainer) explorerContainer.classList.remove('hidden');
        if (locBar) locBar.classList.remove('hidden');
        if (searchCont) searchCont.classList.remove('hidden');
        if (actGroup) actGroup.classList.remove('hidden');
        
        state.currentRepositoryRoot = (tabName === 'repo1') ? 'repository1' : 'repository2';
        
        if (!state.currentRelativePath.startsWith(state.currentRepositoryRoot)) {
            state.currentRelativePath = state.currentRepositoryRoot;
        }
        
        if (shouldPushState) {
            const url = `/folder/${encodeURIComponent(state.currentRelativePath)}`;
            window.history.pushState({ tab: tabName }, "", url);
        }
        
        fetchDirectory(state.currentRelativePath);
    } else {
        // Show specific admin dashboard
        const adminContainer = document.getElementById(`view-${tabName}-container`);
        if (adminContainer) adminContainer.classList.remove('hidden');
        if (locBar) locBar.classList.add('hidden');
        if (searchCont) searchCont.classList.add('hidden');
        
        // Hide upload/new folder actions for non-explorer views
        if (actGroup) actGroup.classList.add('hidden');
        
        if (shouldPushState) {
            window.history.pushState({ tab: tabName }, "", `/`);
        }
        
        // Load data specific to this panel
        if (tabName === 'packages') loadPackages();
        if (tabName === 'users') loadUsers();
        if (tabName === 'licenses') loadLicenses();
        if (tabName === 'admin') loadAdmin();
    }
}

// -----------------------------------------------------------------------------
// 1. Package Administration Logic
// -----------------------------------------------------------------------------
let loadedPackagesDict = {};

async function loadMachines() {
    const tbody = document.getElementById('machines-list-tbody');
    if (!tbody) return;
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;"><i class="fa-solid fa-spinner fa-spin"></i> Loading client machines...</td></tr>`;
    
    try {
        const response = await fetch('/api/admin/machines');
        if (!response.ok) throw new Error('Failed to load client machines');
        
        const machines = await response.json();
        tbody.innerHTML = "";
        
        if (machines.length === 0) {
            tbody.innerHTML = `<tr><td colspan="6" style="text-align:center; color:var(--text-muted);">No store client machines registered.</td></tr>`;
            return;
        }
        
        machines.forEach(m => {
            const tr = document.createElement('tr');
            const statusClass = m.status === 'Online' ? 'badge-active' : 'badge-expired';
            const syncTime = m.last_sync ? m.last_sync.replace('T', ' ').split('.')[0] : 'N/A';
            
            tr.innerHTML = `
                <td><strong>${m.machine_id}</strong></td>
                <td>${m.store_name}</td>
                <td><span class="code">${m.installed_version}</span></td>
                <td><span class="badge ${statusClass}">${m.status}</span></td>
                <td>${syncTime}</td>
                <td>
                    <button class="btn btn-secondary btn-sm btn-view-machine-log" data-id="${m.machine_id}" data-log="${encodeURIComponent(m.log_excerpt || '')}"><i class="fa-solid fa-terminal"></i> View Log</button>
                    <button class="btn btn-danger btn-sm btn-delete-machine" data-id="${m.machine_id}"><i class="fa-solid fa-trash"></i> Delete</button>
                </td>
            `;
            tbody.appendChild(tr);
        });
        
        tbody.querySelectorAll('.btn-view-machine-log').forEach(btn => {
            btn.onclick = async () => {
                const machineId = btn.dataset.id;
                const fallbackLog = decodeURIComponent(btn.dataset.log);
                
                const title = document.getElementById('machine-logs-title');
                title.innerHTML = `<i class="fa-solid fa-terminal"></i> Terminal Logs: ${machineId}`;
                
                const listContainer = document.getElementById('machine-logs-list');
                listContainer.innerHTML = `<div style="text-align:center; padding:20px; color:var(--text-muted);"><i class="fa-solid fa-spinner fa-spin"></i> Fetching terminal logs...</div>`;
                
                openModal('modal-machine-logs');
                
                try {
                    const response = await fetch(`/api/admin/machines/${encodeURIComponent(machineId)}/logs`);
                    if (!response.ok) throw new Error("Failed to load logs");
                    const logs = await response.json();
                    
                    listContainer.innerHTML = "";
                    
                    if (logs.length === 0) {
                        // Fallback to client_machines log_excerpt
                        if (fallbackLog && fallbackLog !== 'null' && fallbackLog !== 'undefined') {
                            listContainer.innerHTML = `
                                <div style="color:var(--text-secondary); margin-bottom:8px; font-weight:bold; font-size:11px;">[FALLBACK LOG EXCERPT]</div>
                                <div style="white-space:pre-wrap; word-break:break-all;">${fallbackLog}</div>
                            `;
                        } else {
                            listContainer.innerHTML = `<div style="text-align:center; padding:10px; color:var(--text-muted);">No log details available for this terminal.</div>`;
                        }
                        return;
                    }
                    
                    logs.forEach(log => {
                        const div = document.createElement('div');
                        div.style.marginBottom = "8px";
                        div.style.paddingBottom = "8px";
                        div.style.borderBottom = "1px solid var(--border-color)";
                        
                        const timeStr = log.timestamp ? log.timestamp.split('T')[0] + ' ' + (log.timestamp.split('T')[1] || '').split('.')[0] : 'N/A';
                        let levelColor = "#0066cc"; // INFO
                        if (log.log_level === 'WARNING') levelColor = "#d97706";
                        if (log.log_level === 'ERROR') levelColor = "#d9272e";
                        if (log.log_level === 'SUCCESS') levelColor = "#16a34a";
                        
                        div.innerHTML = `
                            <span style="color:var(--text-muted); font-size:11px;">[${timeStr}]</span>
                            <span style="color:${levelColor}; font-weight:bold;">[${log.log_level}]</span>
                            <span style="color:var(--text-secondary);">(${log.username})</span>: 
                            <span style="white-space:pre-wrap;">${log.command}</span>
                        `;
                        listContainer.appendChild(div);
                    });
                } catch (err) {
                    listContainer.innerHTML = `<div class="text-danger" style="text-align:center; padding:10px;">${err.message}</div>`;
                }
            };
        });
        
        tbody.querySelectorAll('.btn-delete-machine').forEach(btn => {
            btn.onclick = () => confirmDeleteMachine(btn.dataset.id);
        });
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="6" class="text-danger">${err.message}</td></tr>`;
    }
}

function confirmDeleteMachine(machineId) {
    promptPinDelete('machine', machineId);
}

async function deleteMachineSubmit(machineId, pin) {
    const response = await fetch('/api/admin/machines/delete', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ machine_id: machineId, pin })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to delete machine entry');
    showToast(`Machine "${machineId}" deregistered successfully`, 'success');
    loadMachines();
}

async function loadPackages() {
    loadMachines();
    const tbody = document.getElementById('packages-list-tbody');
    tbody.innerHTML = `<tr><td colspan="3" style="text-align:center;"><i class="fa-solid fa-spinner fa-spin"></i> Loading index...</td></tr>`;
    
    try {
        const response = await fetch('/api/admin/packages');
        if (!response.ok) throw new Error('Failed to load packages index');
        
        const data = await response.json();
        loadedPackagesDict = data.packages || {};
        
        tbody.innerHTML = "";
        const pkgs = Object.values(loadedPackagesDict);
        if (pkgs.length === 0) {
            tbody.innerHTML = `<tr><td colspan="3" style="text-align:center; color:var(--text-muted);">No packages registered in index.json</td></tr>`;
            return;
        }
        
        pkgs.forEach(pkg => {
            const tr = document.createElement('tr');
            tr.className = "file-row";
            tr.innerHTML = `
                <td><strong>${pkg.name}</strong></td>
                <td><span class="badge badge-accent">${pkg.current_version}</span></td>
                <td>${pkg.description || '-'}</td>
            `;
            tr.onclick = () => showPackageDetails(pkg.name);
            tbody.appendChild(tr);
        });
        
        // Load raw json text into text area
        document.getElementById('packages-raw-json-textarea').value = JSON.stringify(data, null, 4);
        
        // Autocomplete setup
        setupPackageAutocomplete();
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="3" class="text-danger">${err.message}</td></tr>`;
    }
}

function showPackageDetails(packageName) {
    const pkg = loadedPackagesDict[packageName];
    if (!pkg) return;
    
    document.getElementById('detail-package-name').textContent = pkg.name;
    const tbody = document.getElementById('package-versions-tbody');
    tbody.innerHTML = "";
    
    const versions = pkg.versions || [];
    versions.forEach(v => {
        const tr = document.createElement('tr');
        tr.innerHTML = `
            <td><strong class="code">${v.version}</strong></td>
            <td>${v.release_date || '-'}</td>
            <td><a href="/download/${state.currentRepositoryRoot}/packages/${encodeURIComponent(v.file)}" class="static-value"><i class="fa-solid fa-file-zipper"></i> ${v.file}</a></td>
            <td><small>${v.changelog || '-'}</small></td>
        `;
        tbody.appendChild(tr);
    });
    
    document.getElementById('package-detail-card').classList.remove('hidden');
}

function setupPackageAutocomplete() {
    const input = document.getElementById('pkg-name');
    const suggestBox = document.getElementById('pkg-name-suggestions');
    
    input.oninput = () => {
        const val = input.value.trim().toLowerCase();
        suggestBox.innerHTML = "";
        
        if (!val) {
            suggestBox.classList.add('hidden');
            return;
        }
        
        const matches = Object.keys(loadedPackagesDict).filter(name => name.toLowerCase().includes(val));
        if (matches.length === 0) {
            suggestBox.classList.add('hidden');
            return;
        }
        
        matches.forEach(m => {
            const div = document.createElement('div');
            div.className = "suggest-item";
            div.textContent = m;
            div.onclick = () => {
                input.value = m;
                suggestBox.classList.add('hidden');
                // Pre-fill description
                const existing = loadedPackagesDict[m];
                if (existing) {
                    document.getElementById('pkg-description').value = existing.description || "";
                }
            };
            suggestBox.appendChild(div);
        });
        suggestBox.classList.remove('hidden');
    };
    
    // Hide when clicking outside
    document.addEventListener('click', (e) => {
        if (e.target !== input) {
            suggestBox.classList.add('hidden');
        }
    });
}

// -----------------------------------------------------------------------------
// 2. User Administration Logic
// -----------------------------------------------------------------------------
async function loadUsers() {
    const tbody = document.getElementById('users-list-tbody');
    tbody.innerHTML = `<tr><td colspan="7" style="text-align:center;"><i class="fa-solid fa-spinner fa-spin"></i> Loading users...</td></tr>`;
    
    try {
        const response = await fetch('/api/admin/users');
        if (!response.ok) throw new Error('Failed to load users list');
        
        const users = await response.json();
        tbody.innerHTML = "";
        
        if (users.length === 0) {
            tbody.innerHTML = `<tr><td colspan="7" style="text-align:center; color:var(--text-muted);">No store users registered.</td></tr>`;
            return;
        }
        
        users.forEach(u => {
            const tr = document.createElement('tr');
            const expDate = u.expiry_date ? u.expiry_date.split('T')[0] : 'N/A';
            const statusClass = u.status === 'Active' ? 'badge-active' : 'badge-expired';
            const userRole = u.role || 'Manager';
            
            tr.innerHTML = `
                <td><strong>${u.username}</strong></td>
                <td><span class="badge badge-accent">${userRole}</span></td>
                <td><span class="code">${u.store_id}</span></td>
                <td>${u.store_name}</td>
                <td>${expDate}</td>
                <td><span class="code">${u.signature}</span></td>
                <td><span class="badge ${statusClass}">${u.status}</span></td>
                <td>
                    <button class="btn btn-secondary btn-sm btn-edit-user" data-username="${u.username}"><i class="fa-solid fa-pen"></i> Edit</button>
                    <button class="btn btn-secondary btn-sm btn-download-user" data-username="${u.username}"><i class="fa-solid fa-download"></i> Download Auth</button>
                    <button class="btn btn-danger btn-sm btn-delete-user" data-username="${u.username}"><i class="fa-solid fa-trash"></i> Delete</button>
                </td>
            `;
            
            tbody.appendChild(tr);
        });
        
        // Bind action buttons
        tbody.querySelectorAll('.btn-edit-user').forEach(btn => {
            btn.onclick = () => openEditUserForm(btn.dataset.username);
        });
        tbody.querySelectorAll('.btn-download-user').forEach(btn => {
            btn.onclick = () => downloadUserAuthFile(btn.dataset.username);
        });
        tbody.querySelectorAll('.btn-delete-user').forEach(btn => {
            btn.onclick = () => confirmDeleteUser(btn.dataset.username);
        });
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-danger">${err.message}</td></tr>`;
    }
}

function downloadUserAuthFile(username) {
    window.location.href = `/api/admin/users/download?username=${encodeURIComponent(username)}`;
}

function openEditUserForm(username) {
    const userForm = document.getElementById('form-user-admin');
    userForm.reset();
    
    // Set Edit title
    document.getElementById('user-modal-title').textContent = "Edit Store User";
    document.getElementById('user-form-mode').value = "edit";
    
    const usernameInput = document.getElementById('user-username');
    usernameInput.value = username;
    usernameInput.readOnly = true; // Username cannot be modified
    
    document.getElementById('user-password-required-star').style.display = "none";
    document.getElementById('user-password').placeholder = "(Unchanged unless entered)";
    
    // Retrieve details from table
    const rows = document.querySelectorAll('#users-table tbody tr');
    let targetRow = null;
    rows.forEach(r => {
        if (r.querySelector('td').textContent.trim() === username) {
            targetRow = r;
        }
    });
    
    if (targetRow) {
        const tds = targetRow.querySelectorAll('td');
        const roleVal = tds[1].textContent.trim();
        document.getElementById('user-role').value = roleVal || 'Manager';
        document.getElementById('user-store-id').value = tds[2].textContent.trim();
        document.getElementById('user-store-name').value = tds[3].textContent.trim();
    }
    
    openModal('modal-user-form');
}

function confirmDeleteUser(username) {
    promptPinDelete('user', username);
}

async function deleteUserSubmit(username, pin) {
    const response = await fetch('/api/admin/users/delete', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ username, pin })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to delete user');
    showToast(`User "${username}" deleted successfully`, 'success');
    loadUsers();
}

// -----------------------------------------------------------------------------
// 3. License Administration Logic
// -----------------------------------------------------------------------------
async function loadLicenses() {
    const tbody = document.getElementById('licenses-list-tbody');
    tbody.innerHTML = `<tr><td colspan="8" style="text-align:center;"><i class="fa-solid fa-spinner fa-spin"></i> Loading licenses...</td></tr>`;
    
    try {
        const response = await fetch('/api/admin/licenses');
        if (!response.ok) throw new Error('Failed to load licenses');
        
        const licenses = await response.json();
        tbody.innerHTML = "";
        
        if (licenses.length === 0) {
            tbody.innerHTML = `<tr><td colspan="8" style="text-align:center; color:var(--text-muted);">No licenses generated.</td></tr>`;
            return;
        }
        
        licenses.forEach(l => {
            const tr = document.createElement('tr');
            const expDate = l.expiry_date ? l.expiry_date.split('T')[0] : 'N/A';
            
            let statusClass = 'badge-active';
            if (l.status === 'Expired') statusClass = 'badge-danger';
            if (l.status === 'Expires Today') statusClass = 'badge-warning';
            
            let remainingText = l.days_left + ' days';
            if (l.days_left < 0) remainingText = `Expired (${Math.abs(l.days_left)} days ago)`;
            
            tr.innerHTML = `
                <td><strong class="code">${l.license_key}</strong></td>
                <td><span class="code">${l.store_id}</span></td>
                <td>${l.store_name}</td>
                <td>${expDate}</td>
                <td>${remainingText}</td>
                <td><span class="code">${l.signature}</span></td>
                <td><span class="badge ${statusClass}">${l.status}</span></td>
                <td>
                    <button class="btn btn-secondary btn-sm btn-upload-lic" data-key="${l.license_key}" title="Upload to B2"><i class="fa-solid fa-cloud-arrow-up text-accent"></i> B2 Sync</button>
                    <button class="btn btn-secondary btn-sm btn-extend-lic" data-key="${l.license_key}" title="Extend license validity"><i class="fa-solid fa-clock"></i> Extend</button>
                    <button class="btn btn-danger btn-sm btn-delete-lic" data-key="${l.license_key}"><i class="fa-solid fa-trash"></i> Delete</button>
                </td>
            `;
            tbody.appendChild(tr);
        });
        
        // Bind listeners
        tbody.querySelectorAll('.btn-upload-lic').forEach(btn => {
            btn.onclick = () => uploadLicenseB2(btn.dataset.key);
        });
        tbody.querySelectorAll('.btn-extend-lic').forEach(btn => {
            btn.onclick = () => openExtendLicenseModal(btn.dataset.key);
        });
        tbody.querySelectorAll('.btn-delete-lic').forEach(btn => {
            btn.onclick = () => confirmDeleteLicense(btn.dataset.key);
        });
    } catch (err) {
        tbody.innerHTML = `<tr><td colspan="8" class="text-danger">${err.message}</td></tr>`;
    }
}

async function uploadLicenseB2(licenseKey) {
    showToast(`Uploading license to B2...`, 'info');
    try {
        const response = await fetch('/api/admin/licenses/upload', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ license_key: licenseKey })
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Failed to upload license');
        
        if (data.simulated) {
            alert(`B2 Sync Info:\n${data.output}`);
        } else {
            showToast(`License uploaded successfully!`, 'success');
            alert(`CLI execution stdout:\n${data.output}`);
        }
    } catch (err) {
        showToast(err.message, 'error');
    }
}

function openExtendLicenseModal(licenseKey) {
    document.getElementById('lic-update-key').value = licenseKey;
    document.getElementById('lic-update-key-display').textContent = licenseKey;
    document.getElementById('lic-update-days').value = 365;
    document.getElementById('lic-update-expiry').value = "";
    
    openModal('modal-license-update');
}

function confirmDeleteLicense(licenseKey) {
    promptPinDelete('license', licenseKey);
}

async function deleteLicenseSubmit(licenseKey, pin) {
    const response = await fetch('/api/admin/licenses/delete', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ license_key: licenseKey, pin })
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Failed to delete license');
    showToast('License key deleted successfully', 'success');
    loadLicenses();
}

// -----------------------------------------------------------------------------
// 4. Admin Properties and Repository Synchronization Logic
// -----------------------------------------------------------------------------
async function loadAdmin() {
    // 1. Fetch properties status
    document.getElementById('prop-root-path').textContent = "Retrieving path...";
    try {
        // Re-use API directory listing to read display path
        const listRes = await fetch('/api/list');
        const listData = await listRes.json();
        
        document.getElementById('prop-root-path').textContent = listData.current_path.split('/repository')[0] || '/app/files';
    } catch {
        document.getElementById('prop-root-path').textContent = "/app/files";
    }
    
    document.getElementById('prop-auth-status').innerHTML = state.authRequired ? '<span class="badge badge-warning">Password Protected</span>' : '<span class="badge badge-success">Open Access</span>';
    
    // Load lists to get sizes
    try {
        const usersRes = await fetch('/api/admin/users');
        const users = await usersRes.json();
        document.getElementById('prop-total-users font-weight-bold').textContent = users.length;
        
        const licensesRes = await fetch('/api/admin/licenses');
        const licenses = await licensesRes.json();
        document.getElementById('prop-total-licenses font-weight-bold').textContent = licenses.length;
    } catch (e) {}
    
    // Check repositories sync status
    checkRepositoriesSync();
}

async function checkRepositoriesSync() {
    const detailsContainer = document.getElementById('sync-comparison-details');
    const badge = document.getElementById('sync-status-badge');
    
    badge.textContent = "Checking...";
    badge.className = "badge badge-pending";
    detailsContainer.innerHTML = `<div style="text-align:center; padding:10px;"><i class="fa-solid fa-circle-notch fa-spin"></i> Checking sync status...</div>`;
    
    try {
        const response = await fetch('/api/admin/sync');
        if (!response.ok) throw new Error('Sync status retrieve failed');
        const data = await response.json();
        
        detailsContainer.innerHTML = "";
        
        const indexSynced = data.index_json_in_sync;
        const u1 = data.repo1_only || [];
        const u2 = data.repo2_only || [];
        const m = data.mismatching_files || [];
        
        const totalDifferences = u1.length + u2.length + m.length + (indexSynced ? 0 : 1);
        
        if (totalDifferences === 0) {
            badge.textContent = "In Sync";
            badge.className = "badge badge-success";
            detailsContainer.innerHTML = `
                <div style="text-align:center; color:var(--color-success); padding: 20px;">
                    <i class="fa-solid fa-circle-check" style="font-size:32px; margin-bottom:8px;"></i>
                    <div>Repositories are perfectly synchronized!</div>
                    <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">Repo 1 and Repo 2 catalogs match exactly.</div>
                </div>
            `;
            return;
        }
        
        badge.textContent = "Out of Sync";
        badge.className = "badge badge-warning";
        
        // Build table of differences
        let html = '<div class="sync-list">';
        
        if (!indexSynced) {
            html += `
                <div class="sync-list-item">
                    <span><i class="fa-solid fa-code text-accent"></i> <strong>index.json</strong></span>
                    <span class="badge badge-warning">Database mismatch</span>
                </div>
            `;
        }
        
        u1.forEach(f => {
            html += `
                <div class="sync-list-item">
                    <span><i class="fa-solid fa-file-zipper text-accent"></i> ${f}</span>
                    <span class="badge badge-accent">Only in Repo 1</span>
                </div>
            `;
        });
        
        u2.forEach(f => {
            html += `
                <div class="sync-list-item">
                    <span><i class="fa-solid fa-file-zipper text-success"></i> ${f}</span>
                    <span class="badge badge-success">Only in Repo 2</span>
                </div>
            `;
        });
        
        m.forEach(diff => {
            html += `
                <div class="sync-list-item">
                    <span><i class="fa-solid fa-triangle-exclamation text-danger"></i> ${diff.file}</span>
                    <span class="badge badge-danger">Checksum mismatch</span>
                </div>
            `;
        });
        
        html += '</div>';
        detailsContainer.innerHTML = html;
        
    } catch (err) {
        badge.textContent = "Error";
        badge.className = "badge badge-danger";
        detailsContainer.innerHTML = `<div class="text-danger">Failed to retrieve status: ${err.message}</div>`;
    }
}

async function triggerSyncSubmit() {
    const detailsContainer = document.getElementById('sync-comparison-details');
    detailsContainer.innerHTML = `
        <div style="text-align:center; padding: 20px;">
            <i class="fa-solid fa-arrows-spin fa-spin" style="font-size:32px; color:var(--color-primary); margin-bottom:8px;"></i>
            <div>Syncing directories...</div>
            <div style="font-size:12px; color:var(--text-muted); margin-top:4px;">Copying files bidirectionally and aligning indexes.</div>
        </div>
    `;
    
    try {
        const response = await fetch('/api/admin/sync', { method: 'POST' });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || 'Sync process failed');
        
        showToast('Repository sync completed!', 'success');
        
        // Log sync details
        const c1 = data.copied_to_repo1 || [];
        const c2 = data.copied_to_repo2 || [];
        
        let msg = "Sync summary:\n";
        if (data.index_json_synced) msg += "- Updated index.json database sync\n";
        if (c2.length > 0) msg += `- Copied to Repo 2: ${c2.join(', ')}\n`;
        if (c1.length > 0) msg += `- Copied to Repo 1: ${c1.join(', ')}\n`;
        if (c1.length === 0 && c2.length === 0 && !data.index_json_synced) msg += "- No files needed copying.\n";
        
        alert(msg);
        loadAdmin();
    } catch (err) {
        showToast(err.message, 'error');
        checkRepositoriesSync();
    }
}

// -----------------------------------------------------------------------------
// 5. Admin Event Listeners Setup
// -----------------------------------------------------------------------------
function setupAdminConsoleListeners() {
    // Modal buttons close triggers
    document.querySelectorAll('.close-modal-btn').forEach(btn => {
        btn.onclick = () => closeModal(btn.dataset.modal);
    });
    
    // Package Administration: Toggle raw json editor
    const btnToggleJson = document.getElementById('btn-toggle-json-editor');
    const packagesListView = document.getElementById('packages-list-view');
    const packagesJsonView = document.getElementById('packages-json-editor-view');
    
    btnToggleJson.onclick = () => {
        const isEditing = !packagesJsonView.classList.contains('hidden');
        if (isEditing) {
            packagesJsonView.classList.add('hidden');
            packagesListView.classList.remove('hidden');
            btnToggleJson.innerHTML = `<i class="fa-solid fa-code"></i> Edit JSON Raw`;
        } else {
            packagesJsonView.classList.remove('hidden');
            packagesListView.classList.add('hidden');
            btnToggleJson.innerHTML = `<i class="fa-solid fa-list"></i> Show Packages List`;
        }
    };
    
    document.getElementById('btn-cancel-raw-json').onclick = () => {
        packagesJsonView.classList.add('hidden');
        packagesListView.classList.remove('hidden');
        btnToggleJson.innerHTML = `<i class="fa-solid fa-code"></i> Edit JSON Raw`;
    };
    
    // Save raw index json catalog
    document.getElementById('btn-save-raw-json').onclick = async () => {
        const text = document.getElementById('packages-raw-json-textarea').value;
        try {
            JSON.parse(text); // Check locally first
        } catch(e) {
            alert("Invalid JSON format! Please check syntax.");
            return;
        }
        
        try {
            const response = await fetch('/api/admin/packages', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({ raw_json: text })
            });
            if (!response.ok) throw new Error('Save failed');
            showToast('Package index.json database updated', 'success');
            packagesJsonView.classList.add('hidden');
            packagesListView.classList.remove('hidden');
            btnToggleJson.innerHTML = `<i class="fa-solid fa-code"></i> Edit JSON Raw`;
            loadPackages();
        } catch (e) {
            showToast('Failed to save index.json', 'error');
        }
    };
    
    document.getElementById('btn-close-package-details').onclick = () => {
        document.getElementById('package-detail-card').classList.add('hidden');
    };
    
    // Form upload package submission
    const formUploadPackage = document.getElementById('form-upload-package');
    formUploadPackage.onsubmit = async (e) => {
        e.preventDefault();
        
        const submitBtn = document.getElementById('btn-upload-package-submit');
        submitBtn.disabled = true;
        submitBtn.innerHTML = `<i class="fa-solid fa-circle-notch fa-spin"></i> Uploading package...`;
        
        const formData = new FormData();
        formData.append('package_name', document.getElementById('pkg-name').value);
        formData.append('version', document.getElementById('pkg-version').value);
        formData.append('description', document.getElementById('pkg-description').value);
        formData.append('changelog', document.getElementById('pkg-changelog').value);
        formData.append('release_date', document.getElementById('pkg-release-date').value);
        formData.append('file', document.getElementById('pkg-file').files[0]);
        
        try {
            const response = await fetch('/api/admin/packages/upload', {
                method: 'POST',
                body: formData
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Failed to upload package');
            
            showToast(`Package uploaded and registered!`, 'success');
            formUploadPackage.reset();
            loadPackages();
        } catch (err) {
            showToast(err.message, 'error');
        } finally {
            submitBtn.disabled = false;
            submitBtn.innerHTML = `<i class="fa-solid fa-circle-check"></i> Upload & Update Index`;
        }
    };
    
    // Store Users Form Modal trigger
    document.getElementById('btn-show-create-user-modal').onclick = () => {
        const userForm = document.getElementById('form-user-admin');
        userForm.reset();
        
        document.getElementById('user-modal-title').textContent = "Create Store User";
        document.getElementById('user-form-mode').value = "create";
        
        const usernameInput = document.getElementById('user-username');
        usernameInput.readOnly = false;
        
        document.getElementById('user-password-required-star').style.display = "inline";
        document.getElementById('user-password').placeholder = "Enter password";
        
        openModal('modal-user-form');
    };
    
    // User form submit (Create or Edit)
    document.getElementById('form-user-admin').onsubmit = async (e) => {
        e.preventDefault();
        
        const mode = document.getElementById('user-form-mode').value;
        const payload = {
            username: document.getElementById('user-username').value.trim(),
            role: document.getElementById('user-role').value,
            store_id: document.getElementById('user-store-id').value.trim(),
            store_name: document.getElementById('user-store-name').value.trim(),
            expiry_days: document.getElementById('user-expiry-days').value
        };
        
        const password = document.getElementById('user-password').value;
        if (password) {
            payload.password = password;
        } else if (mode === 'create') {
            alert('Password is required for user creation!');
            return;
        }
        
        try {
            const method = mode === 'create' ? 'POST' : 'PUT';
            const response = await fetch('/api/admin/users', {
                method: method,
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Operation failed');
            
            showToast(`User user auth file successfully saved`, 'success');
            closeModal('modal-user-form');
            loadUsers();
        } catch (err) {
            alert(`Error: ${err.message}`);
        }
    };
    
    // License Form Modal trigger
    document.getElementById('btn-show-create-license-modal').onclick = () => {
        document.getElementById('form-license-admin').reset();
        openModal('modal-license-form');
    };
    
    // License form suggest key click helper
    document.getElementById('btn-generate-lic-key-helper').onclick = () => {
        const storeId = document.getElementById('lic-store-id').value.trim();
        if (!storeId) {
            alert("Please enter Store ID first to suggest a matching key!");
            return;
        }
        
        const year = new Date().getFullYear();
        const storeSuffix = storeId.replace("STORE-", "").slice(-3) || storeId.substring(storeId.length - 3);
        const randomNum = Math.floor(1000 + Math.random() * 9000);
        
        document.getElementById('lic-key').value = `KGS-${storeSuffix.toUpperCase()}-${year}-${randomNum}`;
    };
    
    // License Form submit
    document.getElementById('form-license-admin').onsubmit = async (e) => {
        e.preventDefault();
        
        const payload = {
            store_id: document.getElementById('lic-store-id').value.trim(),
            store_name: document.getElementById('lic-store-name').value.trim(),
            license_key: document.getElementById('lic-key').value.trim(),
            expiry_days: document.getElementById('lic-expiry-days').value
        };
        
        try {
            const response = await fetch('/api/admin/licenses', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Failed to create license');
            
            showToast('License generated successfully', 'success');
            closeModal('modal-license-form');
            loadLicenses();
        } catch (err) {
            alert(`Error: ${err.message}`);
        }
    };
    
    // License Update validity Form submit
    document.getElementById('form-license-update').onsubmit = async (e) => {
        e.preventDefault();
        
        const licenseKey = document.getElementById('lic-update-key').value;
        const days = document.getElementById('lic-update-days').value;
        const exactDate = document.getElementById('lic-update-expiry').value;
        
        const payload = {
            license_key: licenseKey
        };
        if (exactDate) {
            payload.expiry_date = exactDate;
        } else {
            payload.days = days;
        }
        
        try {
            const response = await fetch('/api/admin/licenses', {
                method: 'PUT',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify(payload)
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || 'Update failed');
            
            showToast('License expiry date extended', 'success');
            closeModal('modal-license-update');
            loadLicenses();
        } catch (err) {
            alert(`Error: ${err.message}`);
        }
    };
    
    // Trigger sync button click
    document.getElementById('btn-trigger-sync').onclick = () => {
        if (confirm("Are you sure you want to trigger bidirectional repository synchronization? This will copy all missing package files between Repository 1 (B2) and Repository 2 (GCP) and align index.json databases.")) {
            triggerSyncSubmit();
        }
    };
    
    // Deletion PIN Approval modal handlers
    const btnConfirmPin = document.getElementById('btn-confirm-delete-pin');
    const btnCancelPin = document.getElementById('btn-cancel-delete-pin');
    
    if (btnConfirmPin) {
        btnConfirmPin.onclick = async () => {
            const pin = document.getElementById('delete-approval-pin').value.trim();
            const errorEl = document.getElementById('delete-pin-error');
            
            if (!pin) {
                errorEl.textContent = "Approval PIN code is required.";
                errorEl.classList.remove('hidden');
                return;
            }
            
            if (!pendingDeleteAction) return;
            
            try {
                if (pendingDeleteAction.type === 'file') {
                    await deleteItems(pendingDeleteAction.payload, pin);
                } else if (pendingDeleteAction.type === 'user') {
                    await deleteUserSubmit(pendingDeleteAction.payload, pin);
                } else if (pendingDeleteAction.type === 'license') {
                    await deleteLicenseSubmit(pendingDeleteAction.payload, pin);
                } else if (pendingDeleteAction.type === 'machine') {
                    await deleteMachineSubmit(pendingDeleteAction.payload, pin);
                }
                closeModal('modal-delete-pin');
                pendingDeleteAction = null;
            } catch (err) {
                errorEl.textContent = err.message || "Invalid approval PIN code.";
                errorEl.classList.remove('hidden');
            }
        };
    }
    
    if (btnCancelPin) {
        btnCancelPin.onclick = () => {
            closeModal('modal-delete-pin');
            pendingDeleteAction = null;
        };
    }
}

