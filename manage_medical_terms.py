#!/usr/bin/env python3
"""
Medical Terminology Management Script
Provides CLI and API tools to manage the dynamic medical terminology knowledge base.
"""

import json
import sys
import argparse
import requests
from pathlib import Path
from typing import Dict, List
from rapidfuzz import fuzz

MEDICAL_TERMINOLOGY_FILE = 'medical_terminology.json'
API_URL = 'http://127.0.0.1:5000'


def load_terminology() -> Dict:
    """Load medical terminology from file."""
    try:
        if Path(MEDICAL_TERMINOLOGY_FILE).exists():
            with open(MEDICAL_TERMINOLOGY_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            print(f"⚠️  No {MEDICAL_TERMINOLOGY_FILE} found. Using API to fetch...")
            response = requests.get(f"{API_URL}/medical-terms")
            if response.status_code == 200:
                return response.json()['terms']
    except Exception as e:
        print(f"❌ Error loading terminology: {e}")
        return {}


def save_terminology(terms: Dict):
    """Save medical terminology to file."""
    try:
        with open(MEDICAL_TERMINOLOGY_FILE, 'w', encoding='utf-8') as f:
            json.dump(terms, f, indent=2, ensure_ascii=False)
        print(f"✅ Saved {len(terms)} terms to {MEDICAL_TERMINOLOGY_FILE}")
    except Exception as e:
        print(f"❌ Error saving terminology: {e}")


def list_terms():
    """List all medical terms and their variations."""
    terms = load_terminology()
    
    if not terms:
        print("No medical terms found.")
        return
    
    print(f"\n📚 Medical Terminology Knowledge Base ({len(terms)} terms)\n")
    print("=" * 80)
    
    for canonical, info in sorted(terms.items()):
        variations = info.get('variations', [])
        category = info.get('category', 'unknown')
        weight = info.get('weight', 'normal')
        
        print(f"\n🔹 {canonical}")
        print(f"   Category: {category} | Weight: {weight}")
        print(f"   Variations ({len(variations)}): {', '.join(variations)}")
    
    print("\n" + "=" * 80)


def add_variation(canonical_term: str, variation: str, use_api: bool = False):
    """Add a new variation to a medical term."""
    
    if use_api:
        # Use API endpoint
        try:
            response = requests.post(
                f"{API_URL}/medical-terms/add",
                json={'canonical_term': canonical_term, 'variation': variation}
            )
            if response.status_code == 200:
                print(f"✅ {response.json()['message']}")
            else:
                print(f"❌ {response.json().get('error', 'Unknown error')}")
        except Exception as e:
            print(f"❌ API error: {e}")
    else:
        # Direct file manipulation
        terms = load_terminology()
        
        if canonical_term not in terms:
            print(f"❌ Term '{canonical_term}' not found in knowledge base")
            print(f"Available terms: {', '.join(terms.keys())}")
            return
        
        variation_lower = variation.lower()
        existing_variations = [v.lower() for v in terms[canonical_term]['variations']]
        
        if variation_lower in existing_variations:
            print(f"⚠️  Variation '{variation}' already exists for '{canonical_term}'")
        else:
            terms[canonical_term]['variations'].append(variation)
            save_terminology(terms)
            print(f"✅ Added variation '{variation}' → '{canonical_term}'")


def test_variation(word: str, threshold: int = 75):
    """Test how a word matches against all medical terms."""
    terms = load_terminology()
    
    if not terms:
        print("No medical terms found.")
        return
    
    print(f"\n🔍 Testing word: '{word}' (threshold: {threshold}%)\n")
    print("=" * 80)
    
    matches = []
    
    for canonical, info in terms.items():
        # Test against canonical term
        score = fuzz.ratio(word.lower(), canonical.lower())
        if score >= threshold:
            matches.append((canonical, word, score, 'canonical'))
        
        # Test against variations
        for variation in info.get('variations', []):
            score = fuzz.ratio(word.lower(), variation.lower())
            if score >= threshold:
                matches.append((canonical, variation, score, 'variation'))
    
    if matches:
        # Sort by score (highest first)
        matches.sort(key=lambda x: x[2], reverse=True)
        
        print(f"Found {len(matches)} matches:\n")
        for canonical, matched_against, score, match_type in matches:
            print(f"  {int(score):3d}% → {canonical:15s} (matched against {match_type}: {matched_against})")
    else:
        print(f"❌ No matches found for '{word}' at threshold {threshold}%")
    
    print("\n" + "=" * 80)


def add_new_term(canonical: str, variations: List[str], category: str = 'medication', weight: str = 'high'):
    """Add a new medical term to the knowledge base."""
    terms = load_terminology()
    
    if canonical in terms:
        print(f"⚠️  Term '{canonical}' already exists")
        print(f"Current variations: {', '.join(terms[canonical]['variations'])}")
        response = input("Do you want to merge variations? (y/n): ")
        if response.lower() == 'y':
            for var in variations:
                if var.lower() not in [v.lower() for v in terms[canonical]['variations']]:
                    terms[canonical]['variations'].append(var)
            save_terminology(terms)
            print(f"✅ Merged variations for '{canonical}'")
        return
    
    terms[canonical] = {
        'variations': variations,
        'category': category,
        'weight': weight
    }
    
    save_terminology(terms)
    print(f"✅ Added new term '{canonical}' with {len(variations)} variations")


def export_terms(output_file: str = 'medical_terms_export.json'):
    """Export medical terminology to a different file."""
    terms = load_terminology()
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(terms, f, indent=2, ensure_ascii=False)
        print(f"✅ Exported {len(terms)} terms to {output_file}")
    except Exception as e:
        print(f"❌ Export error: {e}")


def import_terms(input_file: str, merge: bool = False):
    """Import medical terminology from a file."""
    try:
        with open(input_file, 'r', encoding='utf-8') as f:
            new_terms = json.load(f)
        
        if merge:
            existing_terms = load_terminology()
            # Merge variations
            for canonical, info in new_terms.items():
                if canonical in existing_terms:
                    for var in info.get('variations', []):
                        if var.lower() not in [v.lower() for v in existing_terms[canonical]['variations']]:
                            existing_terms[canonical]['variations'].append(var)
                else:
                    existing_terms[canonical] = info
            save_terminology(existing_terms)
            print(f"✅ Merged {len(new_terms)} terms from {input_file}")
        else:
            save_terminology(new_terms)
            print(f"✅ Imported {len(new_terms)} terms from {input_file} (replaced existing)")
    except Exception as e:
        print(f"❌ Import error: {e}")


def main():
    parser = argparse.ArgumentParser(
        description='Manage medical terminology knowledge base for audio transcription',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all terms
  python manage_medical_terms.py list

  # Add a variation
  python manage_medical_terms.py add-variation Apoquel elkwell

  # Test a word
  python manage_medical_terms.py test elkwell

  # Add a new term
  python manage_medical_terms.py add-term "Benadryl" "benedryl,benadryl,benadril" --category medication

  # Export terms
  python manage_medical_terms.py export backup.json

  # Import terms (merge)
  python manage_medical_terms.py import backup.json --merge
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Command to execute')
    
    # List command
    subparsers.add_parser('list', help='List all medical terms and variations')
    
    # Add variation command
    add_var_parser = subparsers.add_parser('add-variation', help='Add a variation to existing term')
    add_var_parser.add_argument('canonical', help='Canonical medical term')
    add_var_parser.add_argument('variation', help='Variation to add')
    add_var_parser.add_argument('--api', action='store_true', help='Use API endpoint')
    
    # Test command
    test_parser = subparsers.add_parser('test', help='Test how a word matches against terms')
    test_parser.add_argument('word', help='Word to test')
    test_parser.add_argument('--threshold', type=int, default=75, help='Match threshold (default: 75)')
    
    # Add term command
    add_term_parser = subparsers.add_parser('add-term', help='Add a new medical term')
    add_term_parser.add_argument('canonical', help='Canonical medical term')
    add_term_parser.add_argument('variations', help='Comma-separated variations')
    add_term_parser.add_argument('--category', default='medication', help='Term category')
    add_term_parser.add_argument('--weight', default='high', help='Term weight')
    
    # Export command
    export_parser = subparsers.add_parser('export', help='Export terms to file')
    export_parser.add_argument('output', nargs='?', default='medical_terms_export.json', help='Output file')
    
    # Import command
    import_parser = subparsers.add_parser('import', help='Import terms from file')
    import_parser.add_argument('input', help='Input file')
    import_parser.add_argument('--merge', action='store_true', help='Merge with existing terms')
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        return
    
    # Execute command
    if args.command == 'list':
        list_terms()
    elif args.command == 'add-variation':
        add_variation(args.canonical, args.variation, args.api)
    elif args.command == 'test':
        test_variation(args.word, args.threshold)
    elif args.command == 'add-term':
        variations = [v.strip() for v in args.variations.split(',')]
        add_new_term(args.canonical, variations, args.category, args.weight)
    elif args.command == 'export':
        export_terms(args.output)
    elif args.command == 'import':
        import_terms(args.input, args.merge)


if __name__ == '__main__':
    main()
