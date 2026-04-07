// app.js - Frontend JavaScript corrigé

// Utilitaires
function formatError(err) {
    if (err.detail) return err.detail;
    if (err.message) return err.message;
    return JSON.stringify(err);
}

function parseAndFormatDate(dateStr) {
    let date;
    if (dateStr.includes('-')) {
        // Format YYYY-MM-DD
        date = new Date(dateStr + 'T00:00:00');
    } else if (dateStr.includes('/')) {
        // Format DD/MM/YYYY
        const parts = dateStr.split('/');
        if (parts.length !== 3) return null;
        date = new Date(parts[2], parts[1] - 1, parts[0]);
    } else {
        return null;
    }
    
    if (isNaN(date.getTime())) return null;
    return date.toISOString().split('T')[0];
}

function formatStatementAmount(value) {
    return typeof value === 'number' ? value.toFixed(2) : '';
}

function formatInvoiceTva(invoice) {
    if (typeof invoice.tva === 'number' && invoice.tva > 0) {
        return invoice.tva;
    }

    if (
        typeof invoice.ht === 'number' &&
        typeof invoice.ttc === 'number' &&
        invoice.ttc > invoice.ht
    ) {
        return invoice.ttc - invoice.ht;
    }

    return 0;
}

function applyResponsiveTableLabels(table) {
    if (!table) return;

    const headers = Array.from(table.querySelectorAll('thead th')).map((header) =>
        header.textContent.trim()
    );

    if (!headers.length) return;

    table.querySelectorAll('tbody tr').forEach((row) => {
        Array.from(row.children).forEach((cell, index) => {
            if (cell.tagName !== 'TD') return;

            if (cell.hasAttribute('colspan') && Number(cell.getAttribute('colspan')) > 1) {
                cell.setAttribute('data-label', '');
                return;
            }

            cell.setAttribute('data-label', headers[index] || '');
        });
    });
}

function syncResponsiveTables(root = document) {
    root.querySelectorAll('table').forEach((table) => applyResponsiveTableLabels(table));
}

function observeResponsiveTables(root = document) {
    root.querySelectorAll('table').forEach((table) => {
        applyResponsiveTableLabels(table);

        const tbody = table.tBodies[0];
        if (!tbody || tbody.dataset.responsiveObserverAttached === 'true') return;

        const observer = new MutationObserver(() => applyResponsiveTableLabels(table));
        observer.observe(tbody, { childList: true, subtree: true });
        tbody.dataset.responsiveObserverAttached = 'true';
    });
}

const selectedRows = {
    invoices: new Set(),
    statements: new Set(),
    anomalies: new Set()
};

const visibleRows = {
    invoices: [],
    statements: [],
    anomalies: []
};

const selectionMode = {
    invoices: false,
    statements: false,
    anomalies: false
};

const bulkDeleteConfig = {
    invoices: {
        buttonId: 'bulk-delete-invoices',
        selectAllId: 'select-all-invoices',
        summaryId: 'bulk-summary-invoices',
        tableId: 'invoices-table',
        endpoint: '/api/invoices/bulk-delete',
        singular: 'facture',
        plural: 'factures'
    },
    statements: {
        buttonId: 'bulk-delete-statements',
        selectAllId: 'select-all-statements',
        summaryId: 'bulk-summary-statements',
        tableId: 'statements-table',
        endpoint: '/api/statements/bulk-delete',
        singular: 'relevé',
        plural: 'relevés'
    },
    anomalies: {
        buttonId: 'bulk-delete-anomalies',
        selectAllId: 'select-all-anomalies',
        summaryId: 'bulk-summary-anomalies',
        tableId: 'anomalies-table',
        endpoint: '/api/anomalies/bulk-delete',
        singular: 'anomalie',
        plural: 'anomalies'
    }
};

function setVisibleRows(type, ids) {
    visibleRows[type] = ids;
    updateBulkSelectionUI(type);
}

function updateBulkSelectionUI(type) {
    const config = bulkDeleteConfig[type];
    if (!config) return;

    const selectedCount = selectedRows[type].size;
    const visibleCount = visibleRows[type].length;
    const selectedVisibleCount = visibleRows[type].filter((id) => selectedRows[type].has(id)).length;
    const isSelectionModeActive = selectionMode[type] || selectedCount > 0;

    const table = document.getElementById(config.tableId);
    if (table) {
        table.dataset.selectionMode = isSelectionModeActive ? 'active' : 'inactive';
    }

    const button = document.getElementById(config.buttonId);
    if (button) {
        button.disabled = selectedCount < 2;
        button.hidden = !(isSelectionModeActive && selectedCount > 1);
    }

    const summary = document.getElementById(config.summaryId);
    if (summary) {
        const label = selectedCount === 1 ? config.singular : config.plural;
        summary.textContent = `${selectedCount} ${label} sélectionné${selectedCount === 1 ? '' : 's'}`;
        summary.hidden = !isSelectionModeActive;
    }

    const selectAll = document.getElementById(config.selectAllId);
    if (selectAll) {
        selectAll.checked = visibleCount > 0 && selectedVisibleCount === visibleCount;
        selectAll.indeterminate = selectedVisibleCount > 0 && selectedVisibleCount < visibleCount;
        selectAll.hidden = !isSelectionModeActive;
        const selectionColumn = selectAll.closest('.selection-column');
        if (selectionColumn) {
            selectionColumn.hidden = !isSelectionModeActive;
        }
    }
}

function toggleRowSelection(type, id, checked) {
    if (!selectedRows[type]) return;

    if (checked) {
        selectedRows[type].add(id);
        selectionMode[type] = true;
    } else {
        selectedRows[type].delete(id);
        if (selectedRows[type].size === 0) {
            selectionMode[type] = false;
        }
    }

    updateBulkSelectionUI(type);
}

function toggleAllSelections(type, checked) {
    if (!selectedRows[type]) return;
    selectionMode[type] = checked;

    visibleRows[type].forEach((id) => {
        if (checked) {
            selectedRows[type].add(id);
        } else {
            selectedRows[type].delete(id);
        }
    });

    document.querySelectorAll(`[data-select-type="${type}"]`).forEach((input) => {
        input.checked = checked;
    });

    updateBulkSelectionUI(type);
}
function activateSelectionMode(type, initialId = null) {
    selectionMode[type] = true;

    if (initialId !== null && initialId !== undefined) {
        selectedRows[type].add(initialId);
    }

    updateBulkSelectionUI(type);

    if (initialId !== null && initialId !== undefined) {
        const checkbox = document.querySelector(
            `[data-select-type="${type}"][data-row-id="${initialId}"]`
        );
        if (checkbox) {
            checkbox.checked = true;
        }
    }
}

function prepareBulkDelete(type, id) {
    activateSelectionMode(type, id);
}

function bindLongPressSelection(type) {
    const config = bulkDeleteConfig[type];
    if (!config) return;

    const table = document.getElementById(config.tableId);
    if (!table) return;

    table.querySelectorAll('tbody tr[data-row-id]').forEach((row) => {
        if (row.dataset.longPressBound === 'true') return;
        row.dataset.longPressBound = 'true';

        let pressTimer = null;
        let longPressTriggered = false;
        const rowId = Number(row.dataset.rowId);

        const clearPressTimer = () => {
            if (pressTimer) {
                clearTimeout(pressTimer);
                pressTimer = null;
            }
        };

        const isInteractiveTarget = (target) =>
            Boolean(target.closest('button, a, input, select, textarea, label'));

        const startPress = (event) => {
            if (selectionMode[type]) return;
            if (isInteractiveTarget(event.target)) return;

            longPressTriggered = false;
            clearPressTimer();
            pressTimer = setTimeout(() => {
                longPressTriggered = true;
                activateSelectionMode(type, rowId);
            }, 450);
        };

        const endPress = () => {
            clearPressTimer();
        };

        row.addEventListener('mousedown', startPress);
        row.addEventListener('touchstart', startPress, { passive: true });
        row.addEventListener('mouseup', endPress);
        row.addEventListener('mouseleave', endPress);
        row.addEventListener('touchend', endPress);
        row.addEventListener('touchcancel', endPress);
        row.addEventListener('contextmenu', (event) => {
            if (longPressTriggered) {
                event.preventDefault();
            }
        });
    });
}

async function bulkDeleteSelected(type) {
    const config = bulkDeleteConfig[type];
    if (!config) return;

    const ids = Array.from(selectedRows[type]);
    if (!ids.length) return;

    const label = ids.length > 1 ? config.plural : config.singular;
    if (!confirm(`Supprimer ${ids.length} ${label} ?`)) return;

    try {
        const response = await fetch(config.endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ids })
        });

        const data = await response.json();
        if (!response.ok) {
            throw new Error(formatError(data));
        }

        selectionMode[type] = false;
        ids.forEach((id) => selectedRows[type].delete(id));
        updateBulkSelectionUI(type);

        if (type === 'invoices') {
            await loadInvoices();
            await loadAnomalies();
        } else if (type === 'statements') {
            await loadStatements();
            await loadAnomalies();
        } else if (type === 'anomalies') {
            await loadAnomalies();
        }

        const deletedCount = data.deleted_count || 0;
        const deletedLabel = deletedCount === 1 ? config.singular : config.plural;
        alert(`${deletedCount} ${deletedLabel} supprime${deletedCount === 1 ? '' : 's'}`);
    } catch (error) {
        alert(`❌ Erreur: ${formatError(error)}`);
        console.error(`❌ Erreur suppression groupée ${type}:`, error);
    }
}

function getStoredUser() {
    try {
        const rawUser = localStorage.getItem('easycompta_user');
        return rawUser ? JSON.parse(rawUser) : null;
    } catch (error) {
        console.error('❌ Impossible de lire la session utilisateur:', error);
        return null;
    }
}

function logoutUser() {
    localStorage.removeItem('easycompta_user');
    syncAuthNavigation();
    window.location.href = '/';
}

function getUserInitials(user) {
    const first = (user.first_name || '').trim().charAt(0);
    const last = (user.last_name || '').trim().charAt(0);
    const initials = `${first}${last}`.trim();
    return initials || (user.email || 'U').charAt(0).toUpperCase();
}

function toggleProfileMenu() {
    const authNav = document.querySelector('.auth-nav');
    if (!authNav) return;
    authNav.classList.toggle('open');
}

function closeProfileMenu() {
    document.querySelector('.auth-nav')?.classList.remove('open');
}

function openProfileSettings() {
    closeProfileMenu();
    window.location.href = '/static/settings.html';
}

function openProfileOverview() {
    closeProfileMenu();
    window.location.href = '/static/profile.html';
}

function syncAuthNavigation() {
    const authNavSlot = document.getElementById('auth-nav-slot');
    if (!authNavSlot) return;

    const user = getStoredUser();
    if (!user) {
        authNavSlot.innerHTML = '<a href=\"/auth\" class=\"nav-link\">Connexion</a>';
        return;
    }

    const displayName = [user.first_name, user.last_name]
        .filter(Boolean)
        .join(' ')
        .trim() || user.email || 'Compte';
    const initials = getUserInitials(user).toUpperCase();

    authNavSlot.innerHTML = `
        <div class="auth-nav">
            <button type="button" class="auth-nav-trigger" onclick="toggleProfileMenu()">
                <span class="auth-avatar">${initials}</span>
                <span class="auth-nav-text">
                    <span class="auth-nav-label">${displayName}</span>
                    <span class="auth-nav-subtitle">Compte professionnel</span>
                </span>
                <span class="auth-nav-caret">▾</span>
            </button>
            <div class="auth-nav-menu">
                <div class="auth-nav-menu-header">
                    <div class="auth-nav-menu-name">${displayName}</div>
                    <div class="auth-nav-menu-email">${user.email || ''}</div>
                </div>
                <button type="button" class="auth-nav-item" onclick="openProfileOverview()">Profil</button>
                <button type="button" class="auth-nav-item" onclick="openProfileSettings()">Paramètres</button>
                <button type="button" class="auth-nav-item auth-nav-item-danger" onclick="logoutUser()">Déconnexion</button>
            </div>
        </div>
    `;
}

window.logoutUser = logoutUser;
window.toggleProfileMenu = toggleProfileMenu;
window.openProfileSettings = openProfileSettings;
window.openProfileOverview = openProfileOverview;
window.toggleRowSelection = toggleRowSelection;
window.prepareBulkDelete = prepareBulkDelete;

function showPage(pageName) {
    // Masquer toutes les pages
    document.querySelectorAll('.page').forEach(page => {
        page.style.display = 'none';
    });
    
    // Afficher la page demandée
    const page = document.getElementById(pageName);
    if (page) {
        page.style.display = 'block';
    }
    
    // Mettre à jour les liens de navigation
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.remove('active');
    });
    document.querySelector(`[onclick="showPage('${pageName}')"]`)?.classList.add('active');
    
    // Charger les données si nécessaire
    if (pageName === 'factures') loadInvoices();
    else if (pageName === 'releves') loadStatements();
    else if (pageName === 'anomalies') loadAnomalies();
}

// ---------- FACTURES ----------
async function loadInvoices() {
    try {
        const res = await fetch('/api/invoices');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const invoices = await res.json();
        const tbody = document.querySelector('#invoices-table tbody');
        if (!tbody) return;
        setVisibleRows('invoices', invoices.map((inv) => inv.id));
        tbody.innerHTML = invoices.map(inv => `
            <tr data-row-id="${inv.id}">
                <td class="selection-cell">
                    <input
                        type="checkbox"
                        data-select-type="invoices"
                        data-row-id="${inv.id}"
                        aria-label="Sélectionner la facture ${inv.invoice_number || inv.id}"
                        onchange="toggleRowSelection('invoices', ${inv.id}, this.checked)"
                        ${selectedRows.invoices.has(inv.id) ? 'checked' : ''}
                    >
                </td>
                <td>${inv.date ? new Date(inv.date).toLocaleDateString('fr-FR') : ''}</td>
                <td>${inv.invoice_number || ''}</td>
                <td>${inv.client || ''}</td>
                <td>${inv.supplier || ''}</td>
                <td>${inv.invoice_type || ''}</td>
                <td>${typeof inv.ht === 'number' ? inv.ht.toFixed(2) : '0.00'}</td>
                <td>${formatInvoiceTva(inv).toFixed(2)}</td>
                <td>${typeof inv.ttc === 'number' ? inv.ttc.toFixed(2) : '0.00'}</td>
                <td>
                    <div class="table-actions">
                        <button class="btn btn-secondary btn-sm" onclick="editInvoice(${inv.id})">Corriger</button>
                        <button class="btn btn-danger btn-sm" onclick="prepareBulkDelete('invoices', ${inv.id})">Supprimer</button>
                    </div>
                </td>
            </tr>
        `).join('');
        syncResponsiveTables();
    } catch (e) {
        console.error('❌ Erreur chargement factures:', e);
    }
}

async function uploadInvoice(e) {
    const file = e.target.files[0];
    if (!file) return;
    const formData = new FormData();
    formData.append('file', file);
    try {
        const res = await fetch('/api/invoices/upload', { method: 'POST', body: formData });
        if (res.ok) {
            const data = await res.json();
            alert(`✅ Facture importée (ID: ${data.document_id})\nAnomalies: ${data.anomalies.length}`);
            await loadInvoices();
            await loadAnomalies();
            showPage('factures');
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
            console.error('❌ Erreur upload facture:', err);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau upload facture:', error);
    }
    e.target.value = '';
}

window.editInvoice = async function(id) {
    // Récupérer les données actuelles de la facture
    let currentInvoice;
    try {
        const res = await fetch(`/api/invoices/${id}`);
        if (!res.ok) throw new Error('Impossible de récupérer la facture actuelle');
        currentInvoice = await res.json();
    } catch (error) {
        alert('❌ Erreur réseau lors de la récupération de la facture');
        console.error('❌ Erreur récupération facture:', error);
        return;
    }

    // Pré-remplir les prompts avec les valeurs actuelles
    const newDateStr = prompt('Date (YYYY-MM-DD ou DD/MM/YYYY) :', currentInvoice.date ? new Date(currentInvoice.date).toLocaleDateString('fr-FR').split('/').reverse().join('-') : '');
    const newNumber = prompt('N° Facture :', currentInvoice.invoice_number || '');
    const newClient = prompt('Client :', currentInvoice.client || '');
    const newFournisseur = prompt('Fournisseur :', currentInvoice.supplier || '');
    const newType = prompt('Type :', currentInvoice.invoice_type || '');
    const newHtStr = prompt('HT :', currentInvoice.ht ? currentInvoice.ht.toString() : '');
    const newTvaStr = prompt('TVA :', currentInvoice.tva ? currentInvoice.tva.toString() : '');
    const newTtcStr = prompt('TTC :', currentInvoice.ttc ? currentInvoice.ttc.toString() : '');

    // Construire le payload seulement avec les champs modifiés
    const payload = {};

    // Date : parser et formater si modifiée
    if (newDateStr && newDateStr !== (currentInvoice.date ? new Date(currentInvoice.date).toLocaleDateString('fr-FR').split('/').reverse().join('-') : '')) {
        const newDate = parseAndFormatDate(newDateStr);
        if (!newDate) {
            alert('❌ Date invalide. Utilisez YYYY-MM-DD ou DD/MM/YYYY.');
            return;
        }
        payload.date = newDate;
    }

    // Autres champs : ajouter seulement si modifiés et valides
    if (newNumber && newNumber !== (currentInvoice.invoice_number || '')) {
        payload.invoice_number = newNumber;
    }
    if (newClient && newClient !== (currentInvoice.client || '')) {
        payload.client = newClient;
    }
    if (newFournisseur && newFournisseur !== (currentInvoice.supplier || '')) {
        payload.supplier = newFournisseur;
    }
    if (newType && newType !== (currentInvoice.invoice_type || '')) {
        payload.type = newType;
    }
    if (newHtStr && newHtStr !== (currentInvoice.ht ? currentInvoice.ht.toString() : '')) {
        const newHt = parseFloat(newHtStr);
        if (isNaN(newHt) || newHt < 0) {
            alert('❌ HT doit être un nombre positif.');
            return;
        }
        payload.ht = newHt;
    }
    if (newTvaStr && newTvaStr !== (currentInvoice.tva ? currentInvoice.tva.toString() : '')) {
        const newTva = parseFloat(newTvaStr);
        if (isNaN(newTva) || newTva < 0) {
            alert('❌ TVA doit être un nombre positif.');
            return;
        }
        payload.tva = newTva;
    }
    if (newTtcStr && newTtcStr !== (currentInvoice.ttc ? currentInvoice.ttc.toString() : '')) {
        const newTtc = parseFloat(newTtcStr);
        if (isNaN(newTtc) || newTtc < 0) {
            alert('❌ TTC doit être un nombre positif.');
            return;
        }
        payload.ttc = newTtc;
    }

    // Si aucun champ n'a été modifié, annuler
    if (Object.keys(payload).length === 0) {
        alert('ℹ️ Aucun champ modifié.');
        return;
    }

    console.log('📤 Payload envoyé pour mise à jour (champs modifiés seulement):', payload);

    try {
        const res = await fetch(`/api/invoices/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            alert('✅ Facture mise à jour');
            await loadInvoices();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
            console.error('❌ Erreur mise à jour facture:', err);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau mise à jour facture:', error);
    }
};

window.deleteInvoice = async function(id) {
    if (!confirm('Supprimer cette facture ?')) return;
    try {
        const res = await fetch(`/api/invoices/${id}`, { method: 'DELETE' });
        if (res.ok) {
            selectedRows.invoices.delete(id);
            updateBulkSelectionUI('invoices');
            alert('✅ Facture supprimée');
            await loadInvoices();
            await loadAnomalies();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
            console.error('❌ Erreur suppression facture:', err);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau suppression facture:', error);
    }
};

// ---------- RELEVES ----------
async function loadStatements() {
    try {
        const res = await fetch('/api/statements');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const stmts = await res.json();
        const tbody = document.querySelector('#statements-table tbody');
        if (!tbody) return;
        setVisibleRows('statements', stmts.map((statement) => statement.id));
        tbody.innerHTML = stmts.map(s => `
            <tr data-row-id="${s.id}">
                <td class="selection-cell">
                    <input
                        type="checkbox"
                        data-select-type="statements"
                        data-row-id="${s.id}"
                        aria-label="Sélectionner le relevé ${s.id}"
                        onchange="toggleRowSelection('statements', ${s.id}, this.checked)"
                        ${selectedRows.statements.has(s.id) ? 'checked' : ''}
                    >
                </td>
                <td>${s.date ? new Date(s.date).toLocaleDateString('fr-FR') : ''}</td>
                <td>${s.description || ''}</td>
                <td>${formatStatementAmount(s.debit)}</td>
                <td>${formatStatementAmount(s.credit)}</td>
                <td>${formatStatementAmount(s.balance)}</td>
                <td>${s.type || ''}</td>
                <td>
                    <div class="table-actions">
                        <button class="btn btn-secondary btn-sm" onclick="editStatement(${s.id})">Corriger</button>
                        <button class="btn btn-danger btn-sm" onclick="prepareBulkDelete('statements', ${s.id})">Supprimer</button>
                    </div>
                </td>
            </tr>
        `).join('');
        syncResponsiveTables();
    } catch (e) {
        console.error('❌ Erreur chargement relevés:', e);
    }
}

// frontend/app.js - FONCTION uploadStatement() CORRIGÉE

async function uploadStatement(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    const allowedTypes = ['application/pdf', 'image/png', 'image/jpeg', 'image/jpg'];
    if (!allowedTypes.includes(file.type)) {
        alert('❌ Format de fichier non supporté. Utilisez PDF ou image (PNG, JPG).');
        console.error(`❌ Type de fichier non autorisé: ${file.type}`);
        return;
    }
    
    const maxSize = 10 * 1024 * 1024;
    if (file.size > maxSize) {
        alert('❌ Le fichier est trop volumineux (max 10 MB).');
        console.error(`❌ Fichier trop volumineux: ${(file.size / 1024 / 1024).toFixed(2)} MB`);
        return;
    }
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
        console.log(`📤 Upload du relevé: ${file.name} (${(file.size / 1024).toFixed(2)} KB)`);
        
        const res = await fetch('/api/statements/upload', { 
            method: 'POST', 
            body: formData 
        });
        
        if (res.ok) {
            const data = await res.json();
            console.log('✅ Relevé importé:', data);
            
            alert(`✅ Relevé importé avec succès!\n\nID: ${data.document_id}\nAnomalies détectées: ${data.anomalies.length}`);
            
            await loadStatements();
            await loadAnomalies();
            showPage('releves');
        } else {
            const err = await res.json();
            console.error('❌ Erreur upload relevé:', err);
            
            const errorMsg = formatError(err);
            alert(`❌ Erreur lors de l'import du relevé:\n\n${errorMsg}`);
        }
    } catch (error) {
        console.error('❌ Erreur réseau upload relevé:', error);
        alert('❌ Erreur réseau. Vérifiez votre connexion et réessayez.');
    }
    
    e.target.value = '';
}

function formatError(err) {
    console.log('🔍 Objet erreur brut:', err);
    if (typeof err.detail === 'string') {
        return err.detail;
    } else if (Array.isArray(err.detail)) {
        return 'Erreurs de validation : ' + err.detail.map(e => e.msg || e.message || JSON.stringify(e)).join(', ');
    } else if (err.detail && typeof err.detail === 'object') {
        return 'Erreur : ' + JSON.stringify(err.detail);
    } else if (err.message) {
        return err.message;
    }
    return 'Erreur inconnue : ' + JSON.stringify(err);
}
window.editStatement = async function(id) {
    // Récupérer les données actuelles du relevé
    let currentStatement;
    try {
        const res = await fetch(`/api/statements/${id}`);
        if (!res.ok) throw new Error('Impossible de récupérer le relevé actuel');
        currentStatement = await res.json();
    } catch (error) {
        alert('❌ Erreur réseau lors de la récupération du relevé');
        console.error('❌ Erreur récupération relevé:', error);
        return;
    }

    // Pré-remplir les prompts avec les valeurs actuelles
    const newDateStr = prompt('Date (YYYY-MM-DD ou DD/MM/YYYY) :', currentStatement.date ? new Date(currentStatement.date).toLocaleDateString('fr-FR').split('/').reverse().join('-') : '');
    const newDesc = prompt('Description :', currentStatement.description || '');
    const newDebitStr = prompt('Débit :', currentStatement.debit ? currentStatement.debit.toString() : '');
    const newCreditStr = prompt('Crédit :', currentStatement.credit ? currentStatement.credit.toString() : '');
    const newBalanceStr = prompt('Solde :', currentStatement.balance ? currentStatement.balance.toString() : '');
    const newType = prompt('Type :', currentStatement.type || '');

    // Construire le payload seulement avec les champs modifiés
    const payload = {};

    // Date : parser et formater si modifiée
    if (newDateStr && newDateStr !== (currentStatement.date ? new Date(currentStatement.date).toLocaleDateString('fr-FR').split('/').reverse().join('-') : '')) {
        const newDate = parseAndFormatDate(newDateStr);
        if (!newDate) {
            alert('❌ Date invalide. Utilisez YYYY-MM-DD ou DD/MM/YYYY.');
            return;
        }
        payload.date = newDate;
    }

    // Autres champs : ajouter seulement si modifiés et valides
    if (newDesc && newDesc !== (currentStatement.description || '')) {
        payload.description = newDesc;
    }
    if (newDebitStr && newDebitStr !== (currentStatement.debit ? currentStatement.debit.toString() : '')) {
        const newDebit = parseFloat(newDebitStr);
        if (isNaN(newDebit) || newDebit < 0) {
            alert('❌ Débit doit être un nombre positif.');
            return;
        }
        payload.debit = newDebit;
    }
    if (newCreditStr && newCreditStr !== (currentStatement.credit ? currentStatement.credit.toString() : '')) {
        const newCredit = parseFloat(newCreditStr);
        if (isNaN(newCredit) || newCredit < 0) {
            alert('❌ Crédit doit être un nombre positif.');
            return;
        }
        payload.credit = newCredit;
    }
    if (newBalanceStr && newBalanceStr !== (currentStatement.balance ? currentStatement.balance.toString() : '')) {
        const newBalance = parseFloat(newBalanceStr);
        if (isNaN(newBalance)) {
            alert('❌ Solde doit être un nombre.');
            return;
        }
        payload.balance = newBalance;
    }
    if (newType && newType !== (currentStatement.type || '')) {
        payload.type = newType;
    }

    // Si aucun champ n'a été modifié, annuler
    if (Object.keys(payload).length === 0) {
        alert('ℹ️ Aucun champ modifié.');
        return;
    }

    console.log('📤 Payload envoyé pour mise à jour relevé:', payload);

    try {
        const res = await fetch(`/api/statements/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        if (res.ok) {
            alert('✅ Relevé mis à jour');
            await loadStatements();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
            console.error('❌ Erreur mise à jour relevé:', err);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau mise à jour relevé:', error);
    }
};

window.deleteStatement = async function(id) {
    if (!confirm('Supprimer ce relevé ?')) return;
    try {
        const res = await fetch(`/api/statements/${id}`, { method: 'DELETE' });
        if (res.ok) {
            selectedRows.statements.delete(id);
            updateBulkSelectionUI('statements');
            alert('✅ Relevé supprimé');
            await loadStatements();
            await loadAnomalies();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
            console.error('❌ Erreur suppression relevé:', err);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau suppression relevé:', error);
    }
};

// ---------- ANOMALIES ----------
// FIX: Ajouter la fonction loadAnomalies manquante
async function loadAnomalies() {
    try {
        const res = await fetch('/api/anomalies');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const anomalies = await res.json();
        const tbody = document.querySelector('#anomalies-table tbody');
        if (!tbody) return;
        tbody.innerHTML = anomalies.map(anom => `
            <tr>
                <td>${anom.document_type === 'invoice' ? 'Facture' : 'Relevé'}</td>
                <td>${anom.document_id}</td>
                <td>${anom.description || ''}</td>
                <td>${anom.date ? new Date(anom.date).toLocaleDateString('fr-FR') : ''}</td>
                <td>
                    <span class="badge badge-${anom.status === 'resolved' ? 'success' : 'warning'}">
                        ${anom.status === 'resolved' ? 'Résolu' : 'En attente'}
                    </span>
                </td>
                <td>
                    <button class="btn btn-success btn-sm" onclick="resolveAnomaly(${anom.id})">Marquer résolu</button>
                    <button class="btn btn-danger btn-sm" onclick="prepareBulkDelete('anomalies', ${anom.id})">Supprimer</button>
                </td>
            </tr>
        `).join('');
        syncResponsiveTables();
    } catch (e) {
        console.error('❌ Erreur chargement anomalies:', e);
    }
}

// FIX: Ajouter les fonctions manquantes pour gérer les anomalies
async function loadAnomalies() {
    try {
        const res = await fetch('/api/anomalies');
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const anomalies = await res.json();
        const tbody = document.querySelector('#anomalies-table tbody');
        if (!tbody) return;

        setVisibleRows('anomalies', anomalies.map((anomaly) => anomaly.id));
        tbody.innerHTML = anomalies.map((anom) => `
            <tr data-row-id="${anom.id}">
                <td class="selection-cell">
                    <input
                        type="checkbox"
                        data-select-type="anomalies"
                        data-row-id="${anom.id}"
                        aria-label="Sélectionner l'anomalie ${anom.id}"
                        onchange="toggleRowSelection('anomalies', ${anom.id}, this.checked)"
                        ${selectedRows.anomalies.has(anom.id) ? 'checked' : ''}
                    >
                </td>
                <td>${anom.document_type === 'invoice' ? 'Facture' : 'Relevé'}</td>
                <td>${anom.document_id}</td>
                <td>${anom.description || ''}</td>
                <td>${anom.date ? new Date(anom.date).toLocaleDateString('fr-FR') : ''}</td>
                <td>
                    <span class="badge badge-${anom.status === 'resolved' ? 'success' : 'warning'}">
                        ${anom.status === 'resolved' ? 'Résolu' : 'En attente'}
                    </span>
                </td>
                <td>
                    <div class="table-actions">
                        <button class="btn btn-success btn-sm" onclick="resolveAnomaly(${anom.id})">Marquer résolu</button>
                        <button class="btn btn-danger btn-sm" onclick="prepareBulkDelete('anomalies', ${anom.id})">Supprimer</button>
                    </div>
                </td>
            </tr>
        `).join('');
        syncResponsiveTables();
    } catch (e) {
        console.error('❌ Erreur chargement anomalies:', e);
    }
}

window.resolveAnomaly = async function(id) {
    try {
        const res = await fetch(`/api/anomalies/${id}`, {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: 'resolved' })
        });
        if (res.ok) {
            alert('✅ Anomalie marquée comme résolue');
            await loadAnomalies();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau:', error);
    }
};

window.deleteAnomaly = async function(id) {
    if (!confirm('Supprimer cette anomalie ?')) return;
    try {
        const res = await fetch(`/api/anomalies/${id}`, { method: 'DELETE' });
        if (res.ok) {
            selectedRows.anomalies.delete(id);
            updateBulkSelectionUI('anomalies');
            alert('✅ Anomalie supprimée');
            await loadAnomalies();
        } else {
            const err = await res.json();
            alert(`❌ Erreur: ${formatError(err)}`);
        }
    } catch (error) {
        alert('❌ Erreur réseau');
        console.error('❌ Erreur réseau suppression anomalie:', error);
    }
};

// ---------- RAPPORTS ----------
async function loadStats() {
    const month = document.getElementById('stats-month').value;
    const year = document.getElementById('stats-year').value;
    
    try {
        const res = await fetch(`/api/stats/${month}/${year}`);
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        const stats = await res.json();
        
        document.getElementById('stat-invoice-count').textContent = stats.invoice_count;
        document.getElementById('stat-statement-count').textContent = stats.statement_count;
        document.getElementById('stat-total-ht').textContent = stats.total_ht.toFixed(2) + ' DH';
        document.getElementById('stat-total-tva').textContent = stats.total_tva.toFixed(2) + ' DH';
        document.getElementById('stat-total-ttc').textContent = stats.total_ttc.toFixed(2) + ' DH';
        document.getElementById('stat-total-debit').textContent = stats.total_debit.toFixed(2) + ' DH';
        document.getElementById('stat-total-credit').textContent = stats.total_credit.toFixed(2) + ' DH';
        document.getElementById('stat-anomaly-count').textContent = stats.anomaly_count;
    } catch (e) {
        console.error('❌ Erreur chargement stats:', e);
    }
}

// Initialisation au chargement de la page
document.addEventListener('DOMContentLoaded', () => {
    observeResponsiveTables();
    Object.entries(bulkDeleteConfig).forEach(([type, config]) => {
        const selectAll = document.getElementById(config.selectAllId);
        if (selectAll) {
            selectAll.addEventListener('change', (event) => {
                toggleAllSelections(type, event.target.checked);
            });
        }

        const bulkDeleteButton = document.getElementById(config.buttonId);
        if (bulkDeleteButton) {
            bulkDeleteButton.addEventListener('click', () => {
                bulkDeleteSelected(type);
            });
        }

        updateBulkSelectionUI(type);
    });
    // Afficher la première page par défaut
    showPage('factures');
    syncAuthNavigation();

    const invoiceUploadInput = document.getElementById('invoice-upload');
    if (invoiceUploadInput) {
        invoiceUploadInput.addEventListener('change', uploadInvoice);
    }

    const statementUploadInput = document.getElementById('statement-upload');
    if (statementUploadInput) {
        statementUploadInput.addEventListener('change', uploadStatement);
    }
    
    // Ajouter l'événement au bouton des stats
    const applyStatsBtn = document.getElementById('apply-stats-filter');
    if (applyStatsBtn) {
        applyStatsBtn.addEventListener('click', loadStats);
    }
    
    // Charger les stats initiales
    loadStats();
    syncResponsiveTables();
});

document.addEventListener('click', (event) => {
    const authNav = document.querySelector('.auth-nav');
    if (!authNav) return;
    if (!authNav.contains(event.target)) {
        closeProfileMenu();
    }
});
