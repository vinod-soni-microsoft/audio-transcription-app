"""
Direct script to populate Cosmos DB with initial medical terms.
This bypasses the Flask API to avoid connection issues during startup.
"""
import os
import sys
from cosmos_operations import MedicalTerminologyStorage

def main():
    print("\n=== Populating Cosmos DB with Medical Terms ===\n")
    
    # Initialize storage
    storage = MedicalTerminologyStorage()
    
    # Define medical terms to add
    terms_data = [
        {
            "canonical_term": "Apoquel",
            "variations": ["equil", "equell", "equel", "a quill", "apoquil", "aquil", "elkwell", "apocwell"],
            "weight": "high",
            "category": "medication",
            "description": "Allergy medication for dogs"
        },
        {
            "canonical_term": "prednisone",
            "variations": ["predisone", "prednison", "prednizone"],
            "weight": "high",
            "category": "medication",
            "description": "Corticosteroid medication"
        },
        {
            "canonical_term": "Cytopoint",
            "variations": ["cyto point", "cytopointe", "sightpoint"],
            "weight": "high",
            "category": "medication",
            "description": "Injectable therapy for allergic skin disease"
        }
    ]
    
    # Add each term
    for term_data in terms_data:
        print(f"Adding {term_data['canonical_term']}...")
        try:
            result = storage.add_term(
                canonical_term=term_data["canonical_term"],
                variations=term_data["variations"],
                weight=term_data.get("weight", "medium"),
                category=term_data.get("category", "general"),
                description=term_data.get("description", "")
            )
            print(f"  ✓ Added: {result['canonical_term']} with {len(result['variations'])} variations")
        except Exception as e:
            print(f"  ✗ Error adding {term_data['canonical_term']}: {e}")
    
    # Verify data was added
    print("\n=== Verification ===\n")
    try:
        all_terms = storage.get_all_terms()
        print(f"Total terms in database: {len(all_terms)}")
        for term in all_terms:
            print(f"  - {term['canonical_term']}: {len(term['variations'])} variations")
        
        print("\n✓ Data population completed successfully!")
        return 0
    except Exception as e:
        print(f"✗ Error verifying data: {e}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
