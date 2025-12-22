// DOM Elements
const uploadArea = document.getElementById('uploadArea');
const audioFileInput = document.getElementById('audioFile');
const fileInfo = document.getElementById('fileInfo');
const fileName = document.getElementById('fileName');
const fileSize = document.getElementById('fileSize');
const transcribeBtn = document.getElementById('transcribeBtn');
const loading = document.getElementById('loading');
const results = document.getElementById('results');
const transcriptionResult = document.getElementById('transcriptionResult');
const toast = document.getElementById('toast');

let selectedFile = null;
let currentTranscription = '';

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    // Get domain selector - check both radio buttons and select element
    const domainRadios = document.querySelectorAll('input[name="domain"]');
    if (domainRadios.length > 0) {
        // New UI with radio buttons
        domainRadios.forEach(radio => {
            if (radio.checked) {
                console.log('Selected domain:', radio.value);
            }
        });
    }
    
    // File input change
    audioFileInput.addEventListener('change', handleFileSelect);
    
    // Upload area click
    uploadArea.addEventListener('click', () => audioFileInput.click());
    
    // Drag and drop
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
});

function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        displayFile(file);
    }
}

function handleDragOver(e) {
    e.preventDefault();
    uploadArea.classList.add('dragover');
}

function handleDragLeave(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
}

function handleDrop(e) {
    e.preventDefault();
    uploadArea.classList.remove('dragover');
    
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('audio/')) {
        audioFileInput.files = e.dataTransfer.files;
        displayFile(file);
    } else {
        showToast('Please drop an audio file', 'error');
    }
}

function displayFile(file) {
    selectedFile = file;
    fileName.textContent = file.name;
    fileSize.textContent = formatFileSize(file.size);
    
    // Show file info and transcribe button
    fileInfo.style.display = 'flex';
    transcribeBtn.style.display = 'flex';
    
    // Hide results
    results.style.display = 'none';
}

function removeFile() {
    selectedFile = null;
    audioFileInput.value = '';
    fileInfo.style.display = 'none';
    transcribeBtn.style.display = 'none';
}

async function transcribeAudio() {
    if (!selectedFile) {
        showToast('Please select an audio file', 'error');
        return;
    }
    
    // Get selected domain
    let domain = 'medical'; // default
    const domainRadios = document.querySelectorAll('input[name="domain"]');
    if (domainRadios.length > 0) {
        domainRadios.forEach(radio => {
            if (radio.checked) domain = radio.value;
        });
    } else {
        // Fallback to select element if exists
        const domainSelect = document.getElementById('domainSelect');
        if (domainSelect) domain = domainSelect.value;
    }
    
    console.log('Transcribing with domain:', domain);
    
    const formData = new FormData();
    formData.append('audio', selectedFile);
    formData.append('domain', domain);
    
    try {
        loading.style.display = 'flex';
        transcribeBtn.disabled = true;
        
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        if (data.success) {
            currentTranscription = data.transcription;
            transcriptionResult.textContent = data.transcription;
            results.style.display = 'block';
            
            // Scroll to results
            results.scrollIntoView({ behavior: 'smooth', block: 'start' });
            
            showToast('Transcription completed successfully!', 'success');
        } else {
            showToast(data.error || 'Transcription failed', 'error');
        }
    } catch (error) {
        console.error('Transcription error:', error);
        showToast('Error: ' + error.message, 'error');
    } finally {
        loading.style.display = 'none';
        transcribeBtn.disabled = false;
    }
}

function copyTranscription() {
    if (!currentTranscription) {
        showToast('No transcription to copy', 'error');
        return;
    }
    
    navigator.clipboard.writeText(currentTranscription)
        .then(() => showToast('Copied to clipboard!', 'success'))
        .catch(() => showToast('Failed to copy', 'error'));
}

function downloadTranscription() {
    if (!currentTranscription) {
        showToast('No transcription to download', 'error');
        return;
    }
    
    const blob = new Blob([currentTranscription], { type: 'text/plain' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transcription_${Date.now()}.txt`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    
    showToast('Download started!', 'success');
}

function resetForm() {
    removeFile();
    currentTranscription = '';
    results.style.display = 'none';
    clearSearch();
    
    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' });
}

// Search functionality
let searchMatches = [];
let currentMatchIndex = -1;

function searchTranscript() {
    const searchInput = document.getElementById('searchInput');
    const clearBtn = document.getElementById('clearSearch');
    const searchStats = document.getElementById('searchStats');
    const query = searchInput.value.trim();
    
    // Show/hide clear button
    clearBtn.style.display = query ? 'flex' : 'none';
    
    if (!query) {
        // Restore original text if search is empty
        transcriptionResult.innerHTML = escapeHtml(currentTranscription);
        searchStats.textContent = '';
        searchMatches = [];
        currentMatchIndex = -1;
        return;
    }
    
    // Escape special regex characters
    const escapedQuery = query.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    const regex = new RegExp(escapedQuery, 'gi');
    
    // Find all matches
    searchMatches = [...currentTranscription.matchAll(regex)];
    
    if (searchMatches.length === 0) {
        transcriptionResult.innerHTML = escapeHtml(currentTranscription);
        searchStats.textContent = 'No matches';
        searchStats.style.color = 'var(--danger)';
        return;
    }
    
    // Highlight all matches by building HTML with proper replacements
    const parts = [];
    let lastIndex = 0;
    
    searchMatches.forEach(match => {
        // Add text before the match
        parts.push(escapeHtml(currentTranscription.substring(lastIndex, match.index)));
        // Add highlighted match
        parts.push(`<mark class="highlight">${escapeHtml(match[0])}</mark>`);
        lastIndex = match.index + match[0].length;
    });
    
    // Add remaining text after last match
    parts.push(escapeHtml(currentTranscription.substring(lastIndex)));
    
    transcriptionResult.innerHTML = parts.join('');
    searchStats.textContent = `${searchMatches.length} match${searchMatches.length !== 1 ? 'es' : ''}`;
    searchStats.style.color = 'var(--success)';
    
    // Scroll to first match
    const firstHighlight = transcriptionResult.querySelector('mark.highlight');
    if (firstHighlight) {
        firstHighlight.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
}

function clearSearch() {
    const searchInput = document.getElementById('searchInput');
    const clearBtn = document.getElementById('clearSearch');
    const searchStats = document.getElementById('searchStats');
    
    searchInput.value = '';
    clearBtn.style.display = 'none';
    searchStats.textContent = '';
    
    if (currentTranscription) {
        transcriptionResult.innerHTML = escapeHtml(currentTranscription);
    }
    
    searchMatches = [];
    currentMatchIndex = -1;
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
}

function showToast(message, type = 'info') {
    toast.textContent = message;
    toast.className = `toast ${type} show`;
    
    setTimeout(() => {
        toast.classList.remove('show');
    }, 3000);
}
