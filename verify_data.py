"""
Simple script to verify Cosmos DB data.
"""
from cosmos_operations import MedicalTerminologyStorage

storage = MedicalTerminologyStorage()

print("\n=== Cosmos DB Medical Terms ===\n")
terms = storage.get_all_terms()
print(f"Total terms: {len(terms)}\n")

for canonical_term, data in terms.items():
    print(f"✓ {canonical_term}")
    print(f"  Category: {data['category']}")
    print(f"  Variations ({len(data['variations'])}):")
    for var in data['variations']:
        print(f"    - {var}")
    print()
