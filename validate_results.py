import json

# Load the latest transcription
with open('transcribe/20251222_115133_74357cb1-a741-4309-8c45-471d0273736c_transcription.json', 'r', encoding='utf-8') as f:
    data = json.load(f)

transcription = data['transcription']
text_lower = transcription.lower()

print("=" * 80)
print("VALIDATION RESULTS - Customer Concerns Analysis")
print("=" * 80)
print()

# Issue 1: Apoquel vs Equil
print("Issue 1: Medication Name 'Apoquel' Transcription")
print("-" * 80)

apoquel_count = text_lower.count('apoquel')
equil_count = text_lower.count('equil')

print(f"✓ 'Apoquel' (correct) found: {apoquel_count} time(s)")
print(f"✗ 'Equil' (incorrect) found: {equil_count} time(s)")
print()

if equil_count > 0:
    print("⚠ ISSUE PARTIALLY RESOLVED:")
    print("  - Still finding 'Equil' instead of 'Apoquel' in some places")
    print()
    # Find context around 'equil'
    sentences = transcription.split('.')
    for i, sentence in enumerate(sentences):
        if 'equil' in sentence.lower():
            print(f"  Context (sentence {i}):")
            print(f"  {sentence.strip()}.")
            print()
elif apoquel_count > 0:
    print("✅ SUCCESS: 'Apoquel' correctly transcribed!")
    print("  - No 'Equil' errors found")
    # Find context around 'apoquel'
    sentences = transcription.split('.')
    for i, sentence in enumerate(sentences):
        if 'apoquel' in sentence.lower():
            print(f"  Context (sentence {i}):")
            print(f"  {sentence.strip()}.")
            print()
else:
    print("⚠ Note: Neither 'Apoquel' nor 'Equil' found in transcription")

print()
print("=" * 80)
print("Issue 2: Sentence Repetition (especially around 5:15 mark)")
print("-" * 80)

# Check for repeated sentences
sentences = [s.strip() for s in transcription.split('.') if len(s.strip()) > 30]
sentence_dict = {}
repetitions = []

for idx, sentence in enumerate(sentences):
    s_lower = sentence.lower()
    if s_lower in sentence_dict:
        repetitions.append({
            'sentence': sentence,
            'first_occurrence': sentence_dict[s_lower],
            'repeat_occurrence': idx
        })
    else:
        sentence_dict[s_lower] = idx

if repetitions:
    print(f"⚠ ISSUE FOUND: {len(repetitions)} repeated sentence(s) detected")
    print()
    for i, rep in enumerate(repetitions[:5], 1):  # Show first 5
        print(f"  Repetition {i}:")
        print(f"  First at sentence {rep['first_occurrence']}, repeated at sentence {rep['repeat_occurrence']}")
        print(f"  Text: {rep['sentence'][:120]}...")
        print()
else:
    print("✅ SUCCESS: No obvious sentence repetitions detected!")
    print("  - Audio normalization appears to have resolved the quiet audio issue")

print()
print("=" * 80)
print("SUMMARY")
print("=" * 80)

if equil_count == 0 and apoquel_count > 0:
    print("✅ Issue 1 (Apoquel): RESOLVED")
elif equil_count > 0:
    print("⚠ Issue 1 (Apoquel): PARTIALLY RESOLVED (still has 'Equil' errors)")
else:
    print("? Issue 1 (Apoquel): UNABLE TO VERIFY (medication not mentioned)")

if len(repetitions) == 0:
    print("✅ Issue 2 (Repetition): RESOLVED")
else:
    print(f"⚠ Issue 2 (Repetition): PARTIAL ({len(repetitions)} repetitions remain)")

print()
print("Improvements Applied:")
print("  ✓ Medical domain-specific prompts")
print("  ✓ Audio normalization (volume boost + compression)")
print("  ✓ Automatic chunking for large files")
print("=" * 80)
