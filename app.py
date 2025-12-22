"""
Audio Transcription Application using Azure OpenAI
This Flask application provides endpoints for uploading audio files and transcribing them
using Azure OpenAI's Whisper model.
"""

import os
import json
import re
from datetime import datetime
from pathlib import Path
import math
import subprocess
from rapidfuzz import fuzz, process

# Set FFmpeg path BEFORE importing pydub
ffmpeg_bin_path = r"C:\Users\vinodsoni\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.0.1-full_build\bin"
if os.path.exists(ffmpeg_bin_path):
    os.environ['PATH'] = ffmpeg_bin_path + os.pathsep + os.environ.get('PATH', '')

from flask import Flask, request, jsonify, render_template
from werkzeug.utils import secure_filename
from openai import AzureOpenAI
from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from dotenv import load_dotenv
from pydub import AudioSegment
from pydub.utils import which
from cosmos_operations import get_storage

# Configure pydub to use FFmpeg
ffmpeg_path = os.path.join(ffmpeg_bin_path, "ffmpeg.exe")
ffprobe_path = os.path.join(ffmpeg_bin_path, "ffprobe.exe")

if os.path.exists(ffmpeg_path):
    AudioSegment.converter = ffmpeg_path
    AudioSegment.ffmpeg = ffmpeg_path
    AudioSegment.ffprobe = ffprobe_path
else:
    print(f"WARNING: FFmpeg not found at {ffmpeg_path}")

# Load environment variables
load_dotenv()

# Initialize Flask app
app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 500 * 1024 * 1024  # 500MB max file size
app.config['UPLOAD_FOLDER'] = 'audio-recording'
app.config['TRANSCRIBE_FOLDER'] = 'transcribe'

# Allowed audio file extensions
ALLOWED_EXTENSIONS = {'mp3', 'mp4', 'mpeg', 'mpga', 'm4a', 'wav', 'webm', 'ogg', 'flac'}

# Path to dynamic medical terminology knowledge base
MEDICAL_TERMINOLOGY_FILE = 'medical_terminology.json'

# Medical terminology knowledge base for fuzzy correction
# Maps canonical terms to their phonetic variations and importance weight
DEFAULT_MEDICAL_TERMINOLOGY = {
    'Apoquel': {
        'variations': ['equil', 'equell', 'equel', 'a quill', 'apoquil', 'aquil', 'elkwell'],
        'weight': 'high',  # High importance medications
        'category': 'medication'
    },
    'prednisone': {
        'variations': ['predisone', 'prednison', 'prednizone'],
        'weight': 'high',
        'category': 'medication'
    },
    'Cytopoint': {
        'variations': ['cyto point', 'cytopointe', 'sightpoint'],
        'weight': 'high',
        'category': 'medication'
    },
    # Add more medical terms as needed
}

# Fuzzy matching configuration
FUZZY_MATCH_THRESHOLD = 75  # Similarity score threshold (0-100)
MIN_WORD_LENGTH = 3  # Minimum word length to apply fuzzy matching
AUTO_LEARN_ENABLED = True  # Enable automatic learning of new variations
AUTO_LEARN_THRESHOLD = 85  # Higher threshold for auto-learning (more confidence required)

# Initialize storage (Cosmos DB or JSON fallback)
storage = get_storage()

# Load medical terminology with dynamic updates
def load_medical_terminology():
    """Load medical terminology from Cosmos DB or JSON fallback."""
    try:
        terms = storage.get_all_terms()
        if terms:
            app.logger.info(f"Loaded {len(terms)} medical terms from storage")
            return terms
        else:
            app.logger.info("No terms found, using defaults")
            return DEFAULT_MEDICAL_TERMINOLOGY.copy()
    except Exception as e:
        app.logger.warning(f"Error loading medical terminology: {e}, using defaults")
        return DEFAULT_MEDICAL_TERMINOLOGY.copy()

def add_variation_to_term(canonical_term, variation, auto_save=True):
    """Add a new variation to a medical term's known variations."""
    global MEDICAL_TERMINOLOGY
    
    if canonical_term not in MEDICAL_TERMINOLOGY:
        app.logger.warning(f"Cannot add variation: '{canonical_term}' not in medical terminology")
        return False
    
    # Add to storage
    success, message = storage.add_variation(canonical_term, variation)
    
    if success:
        # Update local cache
        variation_lower = variation.lower()
        existing_variations = [v.lower() for v in MEDICAL_TERMINOLOGY[canonical_term]['variations']]
        
        if variation_lower not in existing_variations:
            MEDICAL_TERMINOLOGY[canonical_term]['variations'].append(variation)
        
        app.logger.info(f"✓ {message}")
        return True
    else:
        app.logger.debug(message)
        return False

# Initialize medical terminology from storage
MEDICAL_TERMINOLOGY = load_medical_terminology()

# Domain-specific prompts to guide transcription accuracy
DOMAIN_PROMPTS = {
    'general': 'Transcribe the following audio accurately with proper punctuation and formatting.',
    'medical': '''Transcribe this medical or healthcare audio accurately. Pay special attention to:
- Medical terminology, drug names, and procedures (e.g., Apoquel, prednisone, CBC, urinalysis)
- Anatomical terms and body parts
- Symptoms, diagnoses, and treatment plans
- Dosages and measurements
- Patient care instructions
Maintain professional medical terminology and accuracy.''',
    'legal': '''Transcribe this legal audio accurately. Pay special attention to:
- Legal terminology and Latin phrases
- Case names, statutes, and regulations
- Contract terms and clauses
- Court proceedings terminology
- Proper names of parties, judges, and attorneys
Maintain formal legal language and precision.''',
    'business': '''Transcribe this business audio accurately. Pay special attention to:
- Corporate terminology and jargon
- Financial terms and metrics
- Company names and brands
- Business processes and strategies
- Meeting action items and decisions
Maintain professional business language.''',
    'technical': '''Transcribe this technical or IT audio accurately. Pay special attention to:
- Technical terminology and acronyms
- Programming languages and frameworks
- Software and hardware names
- Technical processes and methodologies
- Version numbers and specifications
Maintain technical accuracy and proper terminology.'''
}

# Initialize Azure OpenAI client
# Initialize Azure OpenAI client
def get_azure_openai_client():
    """Initialize and return Azure OpenAI client with support for both API key and Entra ID auth."""
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-01")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    use_entra_id = os.getenv("USE_ENTRA_ID", "true").lower() == "true"
    
    if not endpoint:
        raise ValueError("AZURE_OPENAI_ENDPOINT not found in environment variables")
    
    # Debug logging
    app.logger.info(f"Endpoint: {endpoint}")
    app.logger.info(f"API Version: {api_version}")
    app.logger.info(f"Use Entra ID: {use_entra_id}")
    
    # Use Entra ID authentication if enabled or if no API key
    if use_entra_id or not api_key:
        app.logger.info("Using Microsoft Entra ID authentication")
        try:
            credential = DefaultAzureCredential(exclude_interactive_browser_credential=False)
            token_provider = get_bearer_token_provider(
                credential, 
                "https://cognitiveservices.azure.com/.default"
            )
            
            return AzureOpenAI(
                azure_endpoint=endpoint,
                api_version=api_version,
                azure_ad_token_provider=token_provider
            )
        except Exception as e:
            app.logger.error(f"Entra ID authentication failed: {e}")
            if not api_key:
                raise ValueError(f"Entra ID authentication failed and no API key provided: {e}")
            app.logger.info("Falling back to API key authentication")
    
    # Use API key authentication
    app.logger.info("Using API key authentication")
    return AzureOpenAI(
        api_key=api_key,
        api_version=api_version,
        azure_endpoint=endpoint
    )
def allowed_file(filename):
    """Check if the uploaded file has an allowed extension."""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def ensure_folders_exist():
    """Ensure required folders exist."""
    Path(app.config['UPLOAD_FOLDER']).mkdir(parents=True, exist_ok=True)
    Path(app.config['TRANSCRIBE_FOLDER']).mkdir(parents=True, exist_ok=True)

@app.route('/')
def index():
    """Render the main page."""
    return render_template('index.html')

@app.route('/manage-terms')
def manage_terms():
    """Render the medical terms management page."""
    return render_template('manage_terms.html')

@app.route('/upload', methods=['POST'])
def upload_audio():
    """
    Handle audio file upload and transcription.
    
    Returns:
        JSON response with transcription text and metadata
    """
    try:
        # Check if file is in request
        if 'audio' not in request.files:
            return jsonify({'error': 'No audio file provided'}), 400
        
        file = request.files['audio']
        
        # Check if file is selected
        if file.filename == '':
            return jsonify({'error': 'No file selected'}), 400
        
        # Validate file type
        if not allowed_file(file.filename):
            return jsonify({'error': f'Invalid file type. Allowed types: {", ".join(ALLOWED_EXTENSIONS)}'}), 400
        
        # Ensure folders exist
        ensure_folders_exist()
        
        # Secure the filename - use original name without timestamp to allow override
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        
        # Delete existing file if it exists
        if os.path.exists(filepath):
            app.logger.info(f"Overwriting existing file: {filepath}")
            os.remove(filepath)
        
        file.save(filepath)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Get domain from request (default to 'general')
        domain = request.form.get('domain', 'general')
        app.logger.info(f"Transcription domain: {domain}")
        
        # Get optional normalization setting (default: disabled for performance)
        # Note: Normalization can add 8+ minutes for large webm files
        enable_normalization = request.form.get('normalize', 'false').lower() == 'true'
        
        # Transcribe audio using Azure OpenAI
        transcription = transcribe_audio(filepath, domain, enable_normalization)
        
        # Save transcription to file
        transcription_filename = f"{timestamp}_{Path(filename).stem}_transcription.json"
        transcription_path = os.path.join(app.config['TRANSCRIBE_FOLDER'], transcription_filename)
        
        transcription_data = {
            'original_filename': filename,
            'saved_filename': filename,
            'transcription': transcription,
            'timestamp': timestamp,
            'date': datetime.now().isoformat()
        }
        
        with open(transcription_path, 'w', encoding='utf-8') as f:
            json.dump(transcription_data, f, ensure_ascii=False, indent=2)
        
        return jsonify({
            'success': True,
            'transcription': transcription,
            'filename': filename,
            'saved_as': filename,
            'transcription_file': transcription_filename
        }), 200
        
    except Exception as e:
        app.logger.error(f"Error processing audio: {str(e)}")
        return jsonify({'error': f'Error processing audio: {str(e)}'}), 500

def normalize_audio(filepath, enable_normalization=True):
    """
    Normalize audio volume levels and apply dynamic range compression.
    This helps improve transcription accuracy for quiet or inconsistent audio.
    
    Args:
        filepath: Path to the audio file
        enable_normalization: Whether to apply normalization (default: True)
        
    Returns:
        Path to normalized audio file (or original if skipped)
    """
    # Skip normalization if disabled
    if not enable_normalization:
        app.logger.info("Audio normalization disabled, using original file")
        return filepath
    
    try:
        # Get file info
        file_size_mb = os.path.getsize(filepath) / (1024 * 1024)
        file_ext = Path(filepath).suffix[1:].lower()
        
        # Skip normalization for webm files > 20MB (too slow to convert)
        if file_ext == 'webm' and file_size_mb > 20:
            app.logger.info(f"Skipping normalization for large webm file ({file_size_mb:.1f}MB) - would be too slow")
            app.logger.info("Using original file. For better accuracy, consider converting to mp3/wav before upload.")
            return filepath
        
        app.logger.info(f"Normalizing audio: {filepath} ({file_size_mb:.1f}MB)")
        
        # Load audio based on format
        if file_ext == 'webm':
            app.logger.info("Processing webm file...")
            audio = AudioSegment.from_file(filepath, format='webm', codec='opus')
        else:
            audio = AudioSegment.from_file(filepath, format=file_ext)
        
        # Normalize volume to target dBFS (increase quiet audio)
        target_dBFS = -20.0
        change_in_dBFS = target_dBFS - audio.dBFS
        normalized_audio = audio.apply_gain(change_in_dBFS)
        
        # Apply dynamic range compression to reduce volume variations
        # This helps with quiet sections that cause repetition issues
        normalized_audio = normalized_audio.compress_dynamic_range(
            threshold=-20.0,
            ratio=4.0,
            attack=5.0,
            release=50.0
        )
        
        # Save normalized audio to temporary file as WAV for best compatibility
        base_path = Path(filepath)
        normalized_path = base_path.parent / f"{base_path.stem}_normalized.wav"
        
        normalized_audio.export(str(normalized_path), format='wav')
        app.logger.info(f"Audio normalized and saved to: {normalized_path}")
        
        return str(normalized_path)
        
    except Exception as e:
        app.logger.error(f"Error normalizing audio: {str(e)}")
        # If normalization fails, return original file
        app.logger.warning("Using original audio file without normalization")
        return filepath

def split_audio_file(filepath, chunk_duration_ms=10 * 60 * 1000):
    """
    Split audio file into smaller chunks.
    
    Args:
        filepath: Path to the audio file
        chunk_duration_ms: Duration of each chunk in milliseconds (default: 10 minutes)
        
    Returns:
        List of paths to chunk files
    """
    try:
        # Verify file exists
        if not os.path.exists(filepath):
            raise FileNotFoundError(f"Audio file not found: {filepath}")
        
        app.logger.info(f"Loading audio file: {filepath}")
        app.logger.info(f"File size: {os.path.getsize(filepath) / (1024*1024):.2f} MB")
        
        # Detect audio format from file extension
        file_ext = Path(filepath).suffix[1:].lower()
        app.logger.info(f"Audio format: {file_ext}")
        
        # Verify FFmpeg is available
        try:
            result = subprocess.run([AudioSegment.converter, '-version'], 
                                  capture_output=True, text=True, timeout=5)
            app.logger.info(f"FFmpeg available: {AudioSegment.converter}")
        except Exception as e:
            app.logger.error(f"FFmpeg not accessible: {e}")
            raise Exception(f"FFmpeg not found or not accessible. Please ensure FFmpeg is installed.")
        
        # Load audio file
        audio = AudioSegment.from_file(filepath, format=file_ext)
        
        # Calculate number of chunks needed
        total_duration = len(audio)
        num_chunks = math.ceil(total_duration / chunk_duration_ms)
        
        app.logger.info(f"Audio duration: {total_duration/1000:.2f}s, splitting into {num_chunks} chunks")
        
        if num_chunks == 1:
            return [filepath]  # No need to split
        
        # Create chunks
        chunk_files = []
        base_path = Path(filepath)
        
        for i in range(num_chunks):
            start_ms = i * chunk_duration_ms
            end_ms = min((i + 1) * chunk_duration_ms, total_duration)
            
            chunk = audio[start_ms:end_ms]
            chunk_filename = f"{base_path.stem}_chunk_{i+1}{base_path.suffix}"
            chunk_path = base_path.parent / chunk_filename
            
            # Export chunk with explicit format
            app.logger.info(f"Exporting chunk {i+1}/{num_chunks} to {chunk_path}")
            chunk.export(str(chunk_path), format=file_ext)
            chunk_files.append(str(chunk_path))
            app.logger.info(f"Created chunk {i+1}/{num_chunks}: {chunk_path}")
        
        return chunk_files
        
    except Exception as e:
        app.logger.error(f"Error splitting audio: {str(e)}")
        raise Exception(f"Failed to split audio file: {str(e)}")

def apply_fuzzy_medical_corrections(text, domain='general', learn_new_variations=True):
    """
    Apply intelligent fuzzy matching to correct medical terminology.
    Uses phonetic similarity to catch variations not in the static dictionary.
    Can automatically learn new variations for future corrections.
    
    Args:
        text: The transcription text to correct
        domain: Domain context (only applies corrections for 'medical' domain)
        learn_new_variations: Whether to automatically learn new variations (default: True)
        
    Returns:
        Tuple of (corrected_text, learned_variations_dict)
    """
    if domain != 'medical':
        return text, {}
    
    app.logger.info("Applying fuzzy medical terminology corrections...")
    
    # Split text into words while preserving punctuation
    words = re.findall(r'\b\w+\b|[^\w\s]', text)
    corrected_words = []
    corrections_made = []
    learned_variations = {}  # Track newly learned variations
    
    for word in words:
        # Skip short words and punctuation
        if len(word) < MIN_WORD_LENGTH or not word.isalnum():
            corrected_words.append(word)
            continue
        
        # Check if word matches any known medical term (case-insensitive)
        best_match = None
        best_score = 0
        matched_term = None
        
        for canonical_term, term_info in MEDICAL_TERMINOLOGY.items():
            # Check exact match with canonical term
            if word.lower() == canonical_term.lower():
                corrected_words.append(canonical_term)
                break
            
            # Check known variations (exact match)
            if word.lower() in [v.lower() for v in term_info['variations']]:
                corrected_words.append(canonical_term)
                corrections_made.append(f"{word} → {canonical_term}")
                break
            
            # Fuzzy match against canonical term
            score = fuzz.ratio(word.lower(), canonical_term.lower())
            if score > best_score and score >= FUZZY_MATCH_THRESHOLD:
                best_score = score
                matched_term = canonical_term
            
            # Fuzzy match against known variations
            for variation in term_info['variations']:
                score = fuzz.ratio(word.lower(), variation.lower())
                if score > best_score and score >= FUZZY_MATCH_THRESHOLD:
                    best_score = score
                    matched_term = canonical_term
        else:
            # If we found a fuzzy match, use it
            if matched_term and best_score >= FUZZY_MATCH_THRESHOLD:
                corrected_words.append(matched_term)
                corrections_made.append(f"{word} → {matched_term} (fuzzy: {best_score}%)")
                
                # Auto-learn: Add this variation if confidence is high enough
                if learn_new_variations and AUTO_LEARN_ENABLED and best_score >= AUTO_LEARN_THRESHOLD:
                    if add_variation_to_term(matched_term, word, auto_save=True):
                        learned_variations[word] = {
                            'canonical': matched_term,
                            'confidence': best_score
                        }
            else:
                corrected_words.append(word)
    
    # Log corrections
    if corrections_made:
        app.logger.info(f"Medical corrections applied: {', '.join(corrections_made)}")
    
    # Log learned variations
    if learned_variations:
        app.logger.info(f"🎓 Auto-learned {len(learned_variations)} new variations: {list(learned_variations.keys())}")
    
    # Reconstruct text with proper spacing
    corrected_text = []
    for i, word in enumerate(corrected_words):
        corrected_text.append(word)
        # Add space after word if:
        # - Not the last word
        # - Current word is not punctuation
        # - Next word is not punctuation
        if i < len(corrected_words) - 1:
            if word.isalnum() and corrected_words[i + 1].isalnum():
                corrected_text.append(' ')
    
    return ''.join(corrected_text), learned_variations

def transcribe_audio(filepath, domain='general', enable_normalization=False):
    """
    Transcribe audio file using Azure OpenAI Whisper model.
    Automatically splits large files into chunks. Audio normalization is optional.
    
    Args:
        filepath: Path to the audio file
        domain: Domain context for specialized prompts (general, medical, legal, business, technical)
        enable_normalization: Whether to normalize audio (default: False for performance)
        
    Returns:
        Transcription text
    """
    chunk_files = []
    normalized_file = None
    try:
        client = get_azure_openai_client()
        deployment_id = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "whisper")
        
        # Get domain-specific prompt
        prompt = DOMAIN_PROMPTS.get(domain, DOMAIN_PROMPTS['general'])
        app.logger.info(f"Using domain: {domain}")
        
        # Check file size
        file_size = os.path.getsize(filepath) / (1024 * 1024)  # Size in MB
        app.logger.info(f"Transcribing file: {filepath} (Size: {file_size:.2f} MB)")
        
        # Normalize audio if requested (disabled by default for performance)
        # Domain-specific prompts are usually more effective than normalization
        normalized_file = normalize_audio(filepath, enable_normalization=enable_normalization)
        normalized_file = normalize_audio(filepath, enable_normalization=False)
        
        # Split audio into chunks (10 minutes each to be safe)
        chunk_files = split_audio_file(normalized_file, chunk_duration_ms=10 * 60 * 1000)
        
        # Transcribe each chunk
        transcriptions = []
        for idx, chunk_file in enumerate(chunk_files, 1):
            app.logger.info(f"Transcribing chunk {idx}/{len(chunk_files)}...")
            
            with open(chunk_file, "rb") as audio_file:
                result = client.audio.transcriptions.create(
                    file=audio_file,
                    model=deployment_id,
                    prompt=prompt
                )
                transcriptions.append(result.text)
                app.logger.info(f"Chunk {idx} transcribed successfully")
        
        # Combine all transcriptions
        full_transcription = " ".join(transcriptions)
        app.logger.info(f"Transcription complete. Total chunks: {len(chunk_files)}")
        
        # Apply fuzzy medical corrections with auto-learning
        app.logger.info("Applying fuzzy medical terminology corrections...")
        full_transcription, learned_variations = apply_fuzzy_medical_corrections(full_transcription, domain, learn_new_variations=True)
        
        # Log learning summary
        if learned_variations:
            app.logger.info(f"✓ Session learning: {len(learned_variations)} new variations added to knowledge base")
        
        return full_transcription
        
    except Exception as e:
        error_msg = str(e)
        app.logger.error(f"Transcription error: {error_msg}")
        raise Exception(f"Transcription failed: {error_msg}")
    
    finally:
        # Clean up chunk files (keep only original)
        for chunk_file in chunk_files:
            if chunk_file != filepath and os.path.exists(chunk_file):
                try:
                    os.remove(chunk_file)
                    app.logger.info(f"Cleaned up chunk file: {chunk_file}")
                except Exception as e:
                    app.logger.warning(f"Failed to delete chunk file {chunk_file}: {e}")
        
        # Clean up normalized file
        if normalized_file and normalized_file != filepath and os.path.exists(normalized_file):
            try:
                os.remove(normalized_file)
                app.logger.info(f"Cleaned up normalized file: {normalized_file}")
            except Exception as e:
                app.logger.warning(f"Failed to delete normalized file {normalized_file}: {e}")

@app.route('/transcriptions', methods=['GET'])
def get_transcriptions():
    """
    Get list of all transcriptions.
    
    Returns:
        JSON array of transcription records
    """
    try:
        ensure_folders_exist()
        transcriptions = []
        
        transcribe_folder = Path(app.config['TRANSCRIBE_FOLDER'])
        for file_path in sorted(transcribe_folder.glob('*.json'), reverse=True):
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                transcriptions.append(data)
        
        return jsonify(transcriptions), 200
        
    except Exception as e:
        app.logger.error(f"Error fetching transcriptions: {str(e)}")
        return jsonify({'error': f'Error fetching transcriptions: {str(e)}'}), 500

# ==================== MEDICAL TERMS MANAGEMENT API ====================

@app.route('/api/medical-terms', methods=['GET'])
def get_medical_terms():
    """Get all medical terminology with configuration."""
    try:
        terms = storage.get_all_terms()
        
        # Convert to list format for easier UI consumption
        terms_list = []
        for canonical, data in terms.items():
            terms_list.append({
                'id': canonical.lower(),
                'canonical_term': canonical,
                'variations': data.get('variations', []),
                'variations_count': len(data.get('variations', [])),
                'weight': data.get('weight', 'high'),
                'category': data.get('category', 'medication'),
                'description': data.get('description', '')
            })
        
        return jsonify({
            'success': True,
            'terms': terms_list,
            'total_terms': len(terms_list),
            'config': {
                'auto_learn_enabled': AUTO_LEARN_ENABLED,
                'fuzzy_threshold': FUZZY_MATCH_THRESHOLD,
                'auto_learn_threshold': AUTO_LEARN_THRESHOLD,
                'storage_type': 'Cosmos DB' if storage.use_cosmos else 'JSON File'
            }
        }), 200
    except Exception as e:
        app.logger.error(f"Error fetching medical terms: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms/<term_id>', methods=['GET'])
def get_medical_term(term_id):
    """Get a specific medical term by ID."""
    try:
        term = storage.get_term_by_id(term_id)
        if term:
            return jsonify({'success': True, 'term': term}), 200
        else:
            return jsonify({'success': False, 'error': 'Term not found'}), 404
    except Exception as e:
        app.logger.error(f"Error fetching term: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms', methods=['POST'])
def create_medical_term():
    """Create a new medical term."""
    try:
        data = request.json
        canonical_term = data.get('canonical_term', '').strip()
        variations = data.get('variations', [])
        weight = data.get('weight', 'high')
        category = data.get('category', 'medication')
        description = data.get('description', '')
        
        if not canonical_term:
            return jsonify({'success': False, 'error': 'canonical_term is required'}), 400
        
        # Validate variations
        if isinstance(variations, str):
            variations = [v.strip() for v in variations.split(',') if v.strip()]
        elif not isinstance(variations, list):
            variations = []
        
        success, message = storage.add_term(
            canonical_term=canonical_term,
            variations=variations,
            weight=weight,
            category=category,
            description=description
        )
        
        if success:
            # Reload terms into local cache
            global MEDICAL_TERMINOLOGY
            MEDICAL_TERMINOLOGY = load_medical_terminology()
            
            return jsonify({
                'success': True,
                'message': message,
                'term': {
                    'id': canonical_term.lower(),
                    'canonical_term': canonical_term,
                    'variations': variations,
                    'weight': weight,
                    'category': category,
                    'description': description
                }
            }), 201
        else:
            return jsonify({'success': False, 'error': message}), 400
            
    except Exception as e:
        app.logger.error(f"Error creating term: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms/<term_id>', methods=['PUT'])
def update_medical_term(term_id):
    """Update an existing medical term."""
    try:
        data = request.json
        
        # Prepare updates
        updates = {}
        if 'canonical_term' in data:
            updates['canonical_term'] = data['canonical_term'].strip()
        if 'variations' in data:
            variations = data['variations']
            if isinstance(variations, str):
                variations = [v.strip() for v in variations.split(',') if v.strip()]
            updates['variations'] = variations
        if 'weight' in data:
            updates['weight'] = data['weight']
        if 'category' in data:
            updates['category'] = data['category']
        if 'description' in data:
            updates['description'] = data['description']
        
        if not updates:
            return jsonify({'success': False, 'error': 'No updates provided'}), 400
        
        success, message = storage.update_term(term_id, updates)
        
        if success:
            # Reload terms into local cache
            global MEDICAL_TERMINOLOGY
            MEDICAL_TERMINOLOGY = load_medical_terminology()
            
            return jsonify({'success': True, 'message': message}), 200
        else:
            return jsonify({'success': False, 'error': message}), 400
            
    except Exception as e:
        app.logger.error(f"Error updating term: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms/<term_id>', methods=['DELETE'])
def delete_medical_term(term_id):
    """Delete a medical term."""
    try:
        success, message = storage.delete_term(term_id)
        
        if success:
            # Reload terms into local cache
            global MEDICAL_TERMINOLOGY
            MEDICAL_TERMINOLOGY = load_medical_terminology()
            
            return jsonify({'success': True, 'message': message}), 200
        else:
            return jsonify({'success': False, 'error': message}), 404
            
    except Exception as e:
        app.logger.error(f"Error deleting term: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms/<term_id>/variations', methods=['POST'])
def add_variation_endpoint(term_id):
    """Add a variation to an existing term."""
    try:
        data = request.json
        variation = data.get('variation', '').strip()
        
        if not variation:
            return jsonify({'success': False, 'error': 'variation is required'}), 400
        
        # Get canonical term from term_id
        term = storage.get_term_by_id(term_id)
        if not term:
            return jsonify({'success': False, 'error': 'Term not found'}), 404
        
        canonical_term = term['canonical_term']
        success, message = storage.add_variation(canonical_term, variation)
        
        if success:
            # Reload terms into local cache
            global MEDICAL_TERMINOLOGY
            MEDICAL_TERMINOLOGY = load_medical_terminology()
            
            return jsonify({'success': True, 'message': message}), 200
        else:
            return jsonify({'success': False, 'error': message}), 400
            
    except Exception as e:
        app.logger.error(f"Error adding variation: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.route('/api/medical-terms/<term_id>/variations/<variation>', methods=['DELETE'])
def delete_variation_endpoint(term_id, variation):
    """Delete a variation from a term."""
    try:
        # Get canonical term from term_id
        term = storage.get_term_by_id(term_id)
        if not term:
            return jsonify({'success': False, 'error': 'Term not found'}), 404
        
        canonical_term = term['canonical_term']
        success, message = storage.delete_variation(canonical_term, variation)
        
        if success:
            # Reload terms into local cache
            global MEDICAL_TERMINOLOGY
            MEDICAL_TERMINOLOGY = load_medical_terminology()
            
            return jsonify({'success': True, 'message': message}), 200
        else:
            return jsonify({'success': False, 'error': message}), 404
            
    except Exception as e:
        app.logger.error(f"Error deleting variation: {str(e)}")
        return jsonify({'success': False, 'error': str(e)}), 500

@app.errorhandler(413)
def request_entity_too_large(error):
    """Handle file too large error."""
    return jsonify({'error': 'File too large. Maximum size is 500MB'}), 413

if __name__ == '__main__':
    # Ensure folders exist on startup
    ensure_folders_exist()
    
    # Run the application
    app.run(debug=True, host='0.0.0.0', port=5000)
