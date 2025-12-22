"""
Test script to upload and transcribe the customer's problematic audio file
with the medical domain to validate the improvements.
"""

import requests
import json
import os

# Configuration
BASE_URL = "http://127.0.0.1:5000"
AUDIO_FILE = "audio-recording/74357cb1-a741-4309-8c45-471d0273736c.webm"
DOMAIN = "medical"

def test_transcription():
    """Upload and transcribe the audio file with medical domain."""
    
    if not os.path.exists(AUDIO_FILE):
        print(f"Error: Audio file not found: {AUDIO_FILE}")
        return
    
    print(f"Testing transcription with domain: {DOMAIN}")
    print(f"Audio file: {AUDIO_FILE}")
    print("-" * 80)
    
    # Prepare the upload
    with open(AUDIO_FILE, 'rb') as f:
        files = {'audio': (os.path.basename(AUDIO_FILE), f, 'audio/webm')}
        data = {'domain': DOMAIN}
        
        print("Uploading and transcribing... (this may take several minutes)")
        
        try:
            response = requests.post(
                f"{BASE_URL}/upload",
                files=files,
                data=data,
                timeout=600  # 10 minute timeout
            )
            
            if response.status_code == 200:
                result = response.json()
                print("\n✓ Transcription successful!")
                print("-" * 80)
                print("Transcription:")
                print("-" * 80)
                print(result['transcription'])
                print("-" * 80)
                
                # Check for the specific issues mentioned by customer
                transcription_lower = result['transcription'].lower()
                
                print("\nValidation Results:")
                print("-" * 80)
                
                # Check for "Apoquel" vs "Equil"
                apoquel_count = transcription_lower.count('apoquel')
                equil_count = transcription_lower.count('equil')
                
                print(f"✓ 'Apoquel' found: {apoquel_count} times")
                print(f"✓ 'Equil' found: {equil_count} times")
                
                if equil_count == 0 and apoquel_count > 0:
                    print("✓ SUCCESS: 'Apoquel' correctly transcribed (no 'Equil' errors)")
                elif equil_count > 0:
                    print("⚠ ISSUE: Still finding 'Equil' instead of 'Apoquel'")
                
                # Check for repetition patterns
                sentences = result['transcription'].split('.')
                repetitions = []
                for i in range(len(sentences) - 1):
                    if len(sentences[i].strip()) > 20:
                        for j in range(i + 1, min(i + 5, len(sentences))):
                            if sentences[i].strip().lower() == sentences[j].strip().lower():
                                repetitions.append(sentences[i].strip())
                
                if repetitions:
                    print(f"⚠ ISSUE: Found {len(repetitions)} potential sentence repetitions")
                    print("Repeated sentences:")
                    for rep in repetitions[:3]:  # Show first 3
                        print(f"  - {rep[:100]}...")
                else:
                    print("✓ SUCCESS: No obvious sentence repetitions detected")
                
                print("-" * 80)
                
                # Save results to file for comparison
                output_file = f"test_results_medical_domain_{result['timestamp']}.json"
                with open(output_file, 'w', encoding='utf-8') as out:
                    json.dump({
                        'domain': DOMAIN,
                        'result': result,
                        'validation': {
                            'apoquel_count': apoquel_count,
                            'equil_count': equil_count,
                            'repetition_count': len(repetitions)
                        }
                    }, out, indent=2, ensure_ascii=False)
                
                print(f"\n✓ Results saved to: {output_file}")
                
            else:
                print(f"✗ Error: {response.status_code}")
                print(response.json())
                
        except requests.exceptions.Timeout:
            print("✗ Error: Request timed out (file may be too large or processing too slow)")
        except Exception as e:
            print(f"✗ Error: {str(e)}")

if __name__ == "__main__":
    test_transcription()
