// DOM Elements
const uploadArea = document.getElementById('uploadArea');
const audioFileInput = document.getElementById('audioFile');
const domainSelect = document.getElementById('domainSelect');
const selectedFileDiv = document.getElementById('selectedFile');
const fileNameSpan = document.getElementById('fileName');
const removeFileBtn = document.getElementById('removeFile');
const transcribeBtn = document.getElementById('transcribeBtn');
const loading = document.getElementById('loading');
const errorAlert = document.getElementById('errorAlert');
const errorMessage = document.getElementById('errorMessage');
const successAlert = document.getElementById('successAlert');
const successMessage = document.getElementById('successMessage');
const resultSection = document.getElementById('resultSection');
const transcriptionText = document.getElementById('transcriptionText');
const resultFilename = document.getElementById('resultFilename');
const copyBtn = document.getElementById('copyBtn');
const loadHistoryBtn = document.getElementById('loadHistoryBtn');
const transcriptionList = document.getElementById('transcriptionList');

let selectedFile = null;

// Initialize event listeners
function init() {
    // File input change
    audioFileInput.addEventListener('change', handleFileSelect);
    
    // Remove file button
    removeFileBtn.addEventListener('click', clearFileSelection);
    
    // Transcribe button
    transcribeBtn.addEventListener('click', transcribeAudio);
    
    // Copy button
    copyBtn.addEventListener('click', copyToClipboard);
    
    // Load history button
    loadHistoryBtn.addEventListener('click', loadTranscriptionHistory);
    
    // Drag and drop events
    uploadArea.addEventListener('dragover', handleDragOver);
    uploadArea.addEventListener('dragleave', handleDragLeave);
    uploadArea.addEventListener('drop', handleDrop);
    
    // Click on upload area (but not on the label button)
    uploadArea.addEventListener('click', (e) => {
        if (e.target.tagName !== 'LABEL' && !e.target.closest('label')) {
            audioFileInput.click();
        }
    });
}

// File selection handlers
function handleFileSelect(e) {
    const file = e.target.files[0];
    if (file) {
        setSelectedFile(file);
    }
}

function setSelectedFile(file) {
    selectedFile = file;
    fileNameSpan.textContent = file.name;
    selectedFileDiv.style.display = 'flex';
    uploadArea.style.display = 'none';
    transcribeBtn.disabled = false;
    hideAlerts();
}

function clearFileSelection() {
    selectedFile = null;
    audioFileInput.value = '';
    selectedFileDiv.style.display = 'none';
    uploadArea.style.display = 'block';
    transcribeBtn.disabled = true;
    hideAlerts();
    resultSection.style.display = 'none';
}

// Drag and drop handlers
function handleDragOver(e) {
    e.preventDefault();
    uploadArea.classList.add('drag-over');
}

function handleDragLeave(e) {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');
}

function handleDrop(e) {
    e.preventDefault();
    uploadArea.classList.remove('drag-over');
    
    const file = e.dataTransfer.files[0];
    if (file && file.type.startsWith('audio/')) {
        audioFileInput.files = e.dataTransfer.files;
        setSelectedFile(file);
    } else {
        showError('Please drop a valid audio file');
    }
}

// Transcription function
async function transcribeAudio() {
    if (!selectedFile) {
        showError('Please select an audio file first');
        return;
    }
    
    // Prepare form data
    const formData = new FormData();
    formData.append('audio', selectedFile);
    formData.append('domain', domainSelect.value);
    
    // Show loading state
    loading.style.display = 'block';
    transcribeBtn.disabled = true;
    hideAlerts();
    resultSection.style.display = 'none';
    
    try {
        const response = await fetch('/upload', {
            method: 'POST',
            body: formData
        });
        
        const data = await response.json();
        
        if (response.ok) {
            displayTranscription(data);
            showSuccess(`Successfully transcribed: ${data.filename}`);
        } else {
            showError(data.error || 'Failed to transcribe audio');
        }
    } catch (error) {
        showError(`Error: ${error.message}`);
    } finally {
        loading.style.display = 'none';
        transcribeBtn.disabled = false;
    }
}

// Display transcription result
function displayTranscription(data) {
    transcriptionText.textContent = data.transcription;
    resultFilename.textContent = data.filename;
    resultSection.style.display = 'block';
    
    // Scroll to result
    resultSection.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

// Copy to clipboard
async function copyToClipboard() {
    const text = transcriptionText.textContent;
    
    try {
        await navigator.clipboard.writeText(text);
        
        // Visual feedback
        const originalText = copyBtn.textContent;
        copyBtn.textContent = '✓ Copied!';
        copyBtn.style.background = '#48bb78';
        
        setTimeout(() => {
            copyBtn.textContent = originalText;
            copyBtn.style.background = '#4299e1';
        }, 2000);
    } catch (error) {
        showError('Failed to copy to clipboard');
    }
}

// Load transcription history
async function loadTranscriptionHistory() {
    try {
        loadHistoryBtn.disabled = true;
        loadHistoryBtn.textContent = 'Loading...';
        
        const response = await fetch('/transcriptions');
        const data = await response.json();
        
        if (response.ok) {
            displayHistory(data);
        } else {
            showError(data.error || 'Failed to load history');
        }
    } catch (error) {
        showError(`Error loading history: ${error.message}`);
    } finally {
        loadHistoryBtn.disabled = false;
        loadHistoryBtn.textContent = '📜 Load History';
    }
}

// Display transcription history
function displayHistory(transcriptions) {
    transcriptionList.innerHTML = '';
    
    if (transcriptions.length === 0) {
        transcriptionList.innerHTML = '<p style="text-align: center; color: #718096;">No transcriptions yet</p>';
        return;
    }
    
    transcriptions.forEach(item => {
        const historyItem = document.createElement('div');
        historyItem.className = 'history-item';
        
        const date = new Date(item.date).toLocaleString();
        
        historyItem.innerHTML = `
            <div class="history-header">
                <span class="history-filename">📄 ${item.original_filename}</span>
                <span class="history-date">${date}</span>
            </div>
            <div class="history-text">${item.transcription}</div>
        `;
        
        transcriptionList.appendChild(historyItem);
    });
}

// Alert functions
function showError(message) {
    errorMessage.textContent = message;
    errorAlert.style.display = 'block';
    successAlert.style.display = 'none';
    
    // Auto-hide after 5 seconds
    setTimeout(() => {
        errorAlert.style.display = 'none';
    }, 5000);
}

function showSuccess(message) {
    successMessage.textContent = message;
    successAlert.style.display = 'block';
    errorAlert.style.display = 'none';
    
    // Auto-hide after 5 seconds
    setTimeout(() => {
        successAlert.style.display = 'none';
    }, 5000);
}

function hideAlerts() {
    errorAlert.style.display = 'none';
    successAlert.style.display = 'none';
}

// Initialize the application
init();
