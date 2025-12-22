// Medical Terms Management JavaScript

let currentTerms = [];
let editingTermId = null;

// Initialize page
document.addEventListener('DOMContentLoaded', () => {
    loadTerms();
});

// Helper function to show errors
function showError(message) {
    console.error(message);
    const alertContainer = document.getElementById('alertContainer');
    if (alertContainer) {
        alertContainer.innerHTML = `
            <div style="background: #fee; border: 1px solid #fcc; color: #c00; padding: 12px 16px; border-radius: 8px; margin-bottom: 16px;">
                ${message}
            </div>
        `;
    }
    const loadingState = document.getElementById('loadingState');
    if (loadingState) loadingState.style.display = 'none';
}

// Load all medical terms
async function loadTerms() {
    try {
        const loadingState = document.getElementById('loadingState');
        if (loadingState) loadingState.style.display = 'block';
        
        const response = await fetch('/api/medical-terms');
        const data = await response.json();
        
        if (data.success) {
            currentTerms = data.terms;
            displayConfig(data.config);
            displayTerms(data.terms);
        } else {
            showError('Failed to load medical terms: ' + data.error);
        }
    } catch (error) {
        showError('Error loading medical terms: ' + error.message);
    }
}

// Display configuration info
function displayConfig(config) {
    // Config info removed from new UI design
    console.log('Config:', config);
}

// Display terms in table
function displayTerms(terms) {
    const loadingState = document.getElementById('loadingState');
    const emptyState = document.getElementById('emptyState');
    const termsTableContainer = document.getElementById('termsTableContainer');
    const termsTableBody = document.getElementById('termsTableBody');
    
    // Update stats cards
    const totalTerms = terms.length;
    const totalVariations = terms.reduce((sum, term) => sum + (term.variations?.length || 0), 0);
    
    document.getElementById('totalTerms').textContent = totalTerms;
    document.getElementById('totalVariations').textContent = totalVariations;
    
    loadingState.style.display = 'none';
    
    if (terms.length === 0) {
        emptyState.style.display = 'block';
        termsTableContainer.style.display = 'none';
        return;
    }
    
    emptyState.style.display = 'none';
    termsTableContainer.style.display = 'block';
    
    // Sort terms alphabetically
    terms.sort((a, b) => a.canonical_term.localeCompare(b.canonical_term));
    
    termsTableBody.innerHTML = terms.map(term => `
        <tr>
            <td><strong>${escapeHtml(term.canonical_term)}</strong></td>
            <td><span class="category-badge category-${escapeHtml(term.category || 'other')}">${escapeHtml(term.category || 'other')}</span></td>
            <td>
                <div style="display: flex; flex-wrap: wrap; gap: 5px;">
                    ${(term.variations || []).map(v => `
                        <span class="variation-badge">
                            ${escapeHtml(v)}
                            <span class="remove-variation" 
                                  onclick="deleteVariation('${term.id}', '${escapeHtml(v)}')"
                                  title="Remove variation">×</span>
                        </span>
                    `).join('')}
                    <button class="btn-secondary" style="padding: 4px 8px; font-size: 12px; border-radius: 6px;" 
                            onclick="openAddVariationModal('${term.id}', '${escapeHtml(term.canonical_term)}')">
                        + Add Variation
                    </button>
                </div>
            </td>
            <td>
                <small style="color: var(--text-secondary);">${escapeHtml(term.description || 'No description')}</small>
            </td>
            <td>
                <div class="action-buttons">
                    <button class="btn-icon btn-edit" onclick="editTerm('${term.id}')" title="Edit term">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7"/>
                            <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z"/>
                        </svg>
                    </button>
                    <button class="btn-icon btn-delete" onclick="deleteTerm('${term.id}', '${escapeHtml(term.canonical_term)}')" title="Delete term">
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
                            <polyline points="3 6 5 6 21 6"/>
                            <path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>
                        </svg>
                    </button>
                </div>
            </td>
        </tr>
    `).join('');
}

// Open add term modal
function openAddTermModal() {
    editingTermId = null;
    document.getElementById('modalTitle').textContent = 'Add New Medical Term';
    document.getElementById('termForm').reset();
    document.getElementById('termId').value = '';
    document.getElementById('termModal').classList.add('active');
}

// Open edit term modal
function editTerm(termId) {
    const term = currentTerms.find(t => t.id === termId);
    if (!term) {
        showError('Term not found');
        return;
    }
    
    editingTermId = termId;
    document.getElementById('modalTitle').textContent = 'Edit Medical Term';
    document.getElementById('termId').value = termId;
    document.getElementById('canonicalTerm').value = term.canonical_term;
    document.getElementById('category').value = term.category || 'medication';
    document.getElementById('variations').value = term.variations.join(', ');
    document.getElementById('weight').value = term.weight || 'high';
    document.getElementById('description').value = term.description || '';
    document.getElementById('termModal').classList.add('active');
}

// Close term modal
function closeTermModal() {
    document.getElementById('termModal').classList.remove('active');
    editingTermId = null;
}

// Save term (create or update)
async function saveTerm(event) {
    event.preventDefault();
    
    const termId = document.getElementById('termId').value;
    const canonicalTerm = document.getElementById('canonicalTerm').value.trim();
    const category = document.getElementById('category').value;
    const variationsText = document.getElementById('variations').value;
    const weight = document.getElementById('weight').value;
    const description = document.getElementById('description').value.trim();
    
    // Parse variations
    const variations = variationsText
        .split(',')
        .map(v => v.trim())
        .filter(v => v.length > 0);
    
    const termData = {
        canonical_term: canonicalTerm,
        category: category,
        variations: variations,
        weight: weight,
        description: description
    };
    
    try {
        let response;
        
        if (editingTermId) {
            // Update existing term
            response = await fetch(`/api/medical-terms/${editingTermId}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(termData)
            });
        } else {
            // Create new term
            response = await fetch('/api/medical-terms', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(termData)
            });
        }
        
        const data = await response.json();
        
        if (data.success) {
            showSuccess(data.message);
            closeTermModal();
            loadTerms(); // Reload terms
        } else {
            showError(data.error || 'Failed to save term');
        }
    } catch (error) {
        showError('Error saving term: ' + error.message);
    }
}

// Delete term
async function deleteTerm(termId, termName) {
    if (!confirm(`Are you sure you want to delete "${termName}" and all its variations?`)) {
        return;
    }
    
    try {
        const response = await fetch(`/api/medical-terms/${termId}`, {
            method: 'DELETE'
        });
        
        const data = await response.json();
        
        if (data.success) {
            showSuccess(data.message);
            loadTerms(); // Reload terms
        } else {
            showError(data.error || 'Failed to delete term');
        }
    } catch (error) {
        showError('Error deleting term: ' + error.message);
    }
}

// Open add variation modal
function openAddVariationModal(termId, termName) {
    document.getElementById('variationTermId').value = termId;
    document.getElementById('variationTermName').textContent = termName;
    document.getElementById('newVariation').value = '';
    document.getElementById('variationModal').classList.add('active');
}

// Close variation modal
function closeVariationModal() {
    document.getElementById('variationModal').classList.remove('active');
}

// Save variation
async function saveVariation(event) {
    event.preventDefault();
    
    const termId = document.getElementById('variationTermId').value;
    const variation = document.getElementById('newVariation').value.trim();
    
    if (!variation) {
        showError('Please enter a variation');
        return;
    }
    
    try {
        const response = await fetch(`/api/medical-terms/${termId}/variations`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ variation: variation })
        });
        
        const data = await response.json();
        
        if (data.success) {
            showSuccess(data.message);
            closeVariationModal();
            loadTerms(); // Reload terms
        } else {
            showError(data.error || 'Failed to add variation');
        }
    } catch (error) {
        showError('Error adding variation: ' + error.message);
    }
}

// Delete variation
async function deleteVariation(termId, variation) {
    if (!confirm(`Remove variation "${variation}"?`)) {
        return;
    }
    
    try {
        const response = await fetch(`/api/medical-terms/${termId}/variations/${encodeURIComponent(variation)}`, {
            method: 'DELETE'
        });
        
        const data = await response.json();
        
        if (data.success) {
            showSuccess(data.message);
            loadTerms(); // Reload terms
        } else {
            showError(data.error || 'Failed to delete variation');
        }
    } catch (error) {
        showError('Error deleting variation: ' + error.message);
    }
}

// UI Helper Functions

function showLoading() {
    document.getElementById('loadingState').style.display = 'block';
    document.getElementById('emptyState').style.display = 'none';
    document.getElementById('termsTable').style.display = 'none';
}

function showSuccess(message) {
    showAlert(message, 'success');
}

function showError(message) {
    showAlert(message, 'error');
}

function showAlert(message, type) {
    const alertContainer = document.getElementById('alertContainer');
    const alert = document.createElement('div');
    alert.className = `alert alert-${type}`;
    alert.textContent = message;
    
    alertContainer.appendChild(alert);
    
    // Auto-remove after 5 seconds
    setTimeout(() => {
        alert.remove();
    }, 5000);
}

function escapeHtml(text) {
    if (text === null || text === undefined) return '';
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
