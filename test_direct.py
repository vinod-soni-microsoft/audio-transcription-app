"""
Direct test of transcription function with medical domain.
This bypasses the Flask app and directly tests the improvements.
"""

import os
import sys
import json
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Import after adding to path
from dotenv import load_dotenv
load_dotenv()

# Set up Flask app context for logging
from flask import Flask
app = Flask(__name__)
app.logger.setLevel('INFO')

# Now import the transcription function
import app as main_app

# Configuration
AUDIO_FILE = "audio-recording/74357cb1-a741-4309-8c45-471d0273736c.webm"
DOMAIN = "medical"

def test_direct_transcription():
    """Directly test transcription function with medical domain."""
    
    if not os.path.exists(AUDIO_FILE):
        print(f"Error: Audio file not found: {AUDIO_FILE}")
        return
    
    print(f"Testing transcription with domain: {DOMAIN}")
    print(f"Audio file: {AUDIO_FILE}")
    print(f"File size: {os.path.getsize(AUDIO_FILE) / (1024*1024):.2f} MB")
    print("-" * 80)
    print("Starting transcription... (this may take several minutes)")
    print("-" * 80)
    
    try:
        # Use app context
        with app.app_context():
            transcription = main_app.transcribe_audio(AUDIO_FILE, domain=DOMAIN)
        
        print("\n✓ Transcription successful!")
        print("-" * 80)
        print("Transcription:")
        print("-" * 80)
        print(transcription)
        print("-" * 80)
        
        # Check for the specific issues mentioned by customer
        transcription_lower = transcription.lower()
        
        print("\nValidation Results:")
        print("-" * 80)
        
        # Check for "Apoquel" vs "Equil"
        apoquel_count = transcription_lower.count('apoquel')
        equil_count = transcription_lower.count('equil')
        
        print(f"'Apoquel' found: {apoquel_count} times")
        print(f"'Equil' found: {equil_count} times")
        
        if equil_count == 0 and apoquel_count > 0:
            print("✓ SUCCESS: 'Apoquel' correctly transcribed (no 'Equil' errors)")
        elif equil_count > 0:
            print("⚠ ISSUE: Still finding 'Equil' instead of 'Apoquel'")
        else:
            print("⚠ Note: Neither 'Apoquel' nor 'Equil' found")
        
        # Check for repetition patterns (simple check)
        sentences = [s.strip() for s in transcription.split('.') if len(s.strip()) > 20]
        repetitions = []
        seen = {}
        for sentence in sentences:
            s_lower = sentence.lower()
            if s_lower in seen:
                repetitions.append(sentence)
            seen[s_lower] = True
        
        if repetitions:
            print(f"⚠ ISSUE: Found {len(repetitions)} repeated sentences")
            print("Examples of repeated sentences:")
            for rep in repetitions[:3]:  # Show first 3
                print(f"  - {rep[:100]}...")
        else:
            print("✓ SUCCESS: No obvious sentence repetitions detected")
        
        print("-" * 80)
        
        # Save results to file for comparison
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        output_file = f"test_results_medical_{timestamp}.json"
        with open(output_file, 'w', encoding='utf-8') as out:
            json.dump({
                'domain': DOMAIN,
                'timestamp': timestamp,
                'transcription': transcription,
                'validation': {
                    'apoquel_count': apoquel_count,
                    'equil_count': equil_count,
                    'repetition_count': len(repetitions),
                    'repeated_sentences': repetitions[:5]  # Save first 5
                }
            }, out, indent=2, ensure_ascii=False)
        
        print(f"\n✓ Full results saved to: {output_file}")
        return transcription
        
    except Exception as e:
        print(f"✗ Error during transcription: {str(e)}")
        import traceback
        traceback.print_exc()
        return None

if __name__ == "__main__":
    test_direct_transcription()
