"""
Cosmos DB Operations for Medical Terminology Management
Provides CRUD operations with fallback to JSON file storage.
"""

import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from azure.cosmos import exceptions
from cosmos_config import get_cosmos_manager

logger = logging.getLogger(__name__)

# Fallback JSON file path
JSON_FALLBACK_FILE = 'medical_terminology.json'

class MedicalTerminologyStorage:
    """Handles medical terminology storage with Cosmos DB and JSON fallback"""
    
    def __init__(self):
        """Initialize storage with Cosmos DB or JSON fallback"""
        self.cosmos_manager = get_cosmos_manager()
        self.use_cosmos = self.cosmos_manager.is_connected()
        
        if self.use_cosmos:
            logger.info("Using Cosmos DB for medical terminology storage")
        else:
            logger.info("Using JSON file fallback for medical terminology storage")
    
    def get_all_terms(self) -> Dict[str, dict]:
        """
        Retrieve all medical terms
        Returns: Dictionary with canonical_term as key
        """
        if self.use_cosmos:
            return self._get_all_from_cosmos()
        else:
            return self._get_all_from_json()
    
    def get_term_by_id(self, term_id: str) -> Optional[dict]:
        """
        Retrieve a specific medical term by ID
        Returns: Term dictionary or None if not found
        """
        if self.use_cosmos:
            return self._get_term_from_cosmos(term_id)
        else:
            terms = self._get_all_from_json()
            for canonical, data in terms.items():
                if term_id.lower() == canonical.lower():
                    return {
                        'id': canonical.lower(),
                        'canonical_term': canonical,
                        **data
                    }
            return None
    
    def add_term(self, canonical_term: str, variations: List[str] = None, 
                 weight: str = 'high', category: str = 'medication', 
                 description: str = '') -> Tuple[bool, str]:
        """
        Add a new medical term
        Returns: (success, message)
        """
        if self.use_cosmos:
            return self._add_term_to_cosmos(canonical_term, variations, weight, category, description)
        else:
            return self._add_term_to_json(canonical_term, variations, weight, category)
    
    def add_variation(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """
        Add a variation to an existing term
        Returns: (success, message)
        """
        if self.use_cosmos:
            return self._add_variation_to_cosmos(canonical_term, variation)
        else:
            return self._add_variation_to_json(canonical_term, variation)
    
    def update_term(self, term_id: str, updates: dict) -> Tuple[bool, str]:
        """
        Update an existing term
        Returns: (success, message)
        """
        if self.use_cosmos:
            return self._update_term_in_cosmos(term_id, updates)
        else:
            return self._update_term_in_json(term_id, updates)
    
    def delete_term(self, term_id: str) -> Tuple[bool, str]:
        """
        Delete a medical term
        Returns: (success, message)
        """
        if self.use_cosmos:
            return self._delete_term_from_cosmos(term_id)
        else:
            return self._delete_term_from_json(term_id)
    
    def delete_variation(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """
        Delete a variation from a term
        Returns: (success, message)
        """
        if self.use_cosmos:
            return self._delete_variation_from_cosmos(canonical_term, variation)
        else:
            return self._delete_variation_from_json(canonical_term, variation)
    
    # Cosmos DB implementation methods
    
    def _get_all_from_cosmos(self) -> Dict[str, dict]:
        """Retrieve all terms from Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            query = "SELECT * FROM c"
            items = list(container.query_items(
                query=query,
                enable_cross_partition_query=True
            ))
            
            # Convert to app format
            result = {}
            for item in items:
                canonical = item['canonical_term']
                result[canonical] = {
                    'variations': item.get('variations', []),
                    'weight': item.get('weight', 'high'),
                    'category': item.get('category', 'medication'),
                    'description': item.get('description', '')
                }
            
            return result
        except Exception as e:
            logger.error(f"Failed to get terms from Cosmos DB: {str(e)}")
            return {}
    
    def _get_term_from_cosmos(self, term_id: str) -> Optional[dict]:
        """Retrieve a specific term from Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            # Query by ID (case-insensitive)
            query = f"SELECT * FROM c WHERE LOWER(c.id) = '{term_id.lower()}'"
            items = list(container.query_items(
                query=query,
                enable_cross_partition_query=True
            ))
            
            return items[0] if items else None
        except Exception as e:
            logger.error(f"Failed to get term from Cosmos DB: {str(e)}")
            return None
    
    def _add_term_to_cosmos(self, canonical_term: str, variations: List[str], 
                           weight: str, category: str, description: str) -> Tuple[bool, str]:
        """Add a new term to Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            
            # Check if term already exists
            term_id = canonical_term.lower()
            existing = self._get_term_from_cosmos(term_id)
            if existing:
                return False, f"Term '{canonical_term}' already exists"
            
            # Create new term
            new_term = {
                'id': term_id,
                'canonical_term': canonical_term,
                'variations': variations or [],
                'weight': weight,
                'category': category,
                'description': description,
                'created_at': datetime.utcnow().isoformat(),
                'updated_at': datetime.utcnow().isoformat()
            }
            
            container.create_item(body=new_term)
            logger.info(f"Added new term to Cosmos DB: {canonical_term}")
            return True, f"Successfully added term '{canonical_term}'"
            
        except Exception as e:
            error_msg = f"Failed to add term to Cosmos DB: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _add_variation_to_cosmos(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """Add a variation to an existing term in Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            
            # Get existing term
            term_id = canonical_term.lower()
            term = self._get_term_from_cosmos(term_id)
            
            if not term:
                return False, f"Term '{canonical_term}' not found"
            
            # Check if variation already exists (case-insensitive)
            variations = term.get('variations', [])
            if variation.lower() in [v.lower() for v in variations]:
                return False, f"Variation '{variation}' already exists for '{canonical_term}'"
            
            # Add variation
            variations.append(variation)
            term['variations'] = variations
            term['updated_at'] = datetime.utcnow().isoformat()
            
            # Update in Cosmos DB
            container.replace_item(item=term['id'], body=term)
            logger.info(f"Added variation '{variation}' to '{canonical_term}' in Cosmos DB")
            return True, f"Successfully added variation '{variation}'"
            
        except Exception as e:
            error_msg = f"Failed to add variation to Cosmos DB: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _update_term_in_cosmos(self, term_id: str, updates: dict) -> Tuple[bool, str]:
        """Update an existing term in Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            
            # Get existing term
            term = self._get_term_from_cosmos(term_id)
            if not term:
                return False, f"Term with ID '{term_id}' not found"
            
            # Apply updates
            for key, value in updates.items():
                if key not in ['id', 'created_at']:  # Don't allow changing ID or creation date
                    term[key] = value
            
            term['updated_at'] = datetime.utcnow().isoformat()
            
            # Update in Cosmos DB
            container.replace_item(item=term['id'], body=term)
            logger.info(f"Updated term '{term_id}' in Cosmos DB")
            return True, f"Successfully updated term"
            
        except Exception as e:
            error_msg = f"Failed to update term in Cosmos DB: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _delete_term_from_cosmos(self, term_id: str) -> Tuple[bool, str]:
        """Delete a term from Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            
            # Get term to find partition key
            term = self._get_term_from_cosmos(term_id)
            if not term:
                return False, f"Term with ID '{term_id}' not found"
            
            # Delete from Cosmos DB
            container.delete_item(item=term['id'], partition_key=term['category'])
            logger.info(f"Deleted term '{term_id}' from Cosmos DB")
            return True, f"Successfully deleted term"
            
        except Exception as e:
            error_msg = f"Failed to delete term from Cosmos DB: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    def _delete_variation_from_cosmos(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """Delete a variation from a term in Cosmos DB"""
        try:
            container = self.cosmos_manager.get_container()
            
            # Get existing term
            term_id = canonical_term.lower()
            term = self._get_term_from_cosmos(term_id)
            
            if not term:
                return False, f"Term '{canonical_term}' not found"
            
            # Remove variation
            variations = term.get('variations', [])
            original_count = len(variations)
            variations = [v for v in variations if v.lower() != variation.lower()]
            
            if len(variations) == original_count:
                return False, f"Variation '{variation}' not found for '{canonical_term}'"
            
            term['variations'] = variations
            term['updated_at'] = datetime.utcnow().isoformat()
            
            # Update in Cosmos DB
            container.replace_item(item=term['id'], body=term)
            logger.info(f"Deleted variation '{variation}' from '{canonical_term}' in Cosmos DB")
            return True, f"Successfully deleted variation '{variation}'"
            
        except Exception as e:
            error_msg = f"Failed to delete variation from Cosmos DB: {str(e)}"
            logger.error(error_msg)
            return False, error_msg
    
    # JSON file fallback methods
    
    def _get_all_from_json(self) -> Dict[str, dict]:
        """Retrieve all terms from JSON file"""
        try:
            with open(JSON_FALLBACK_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except Exception as e:
            logger.error(f"Failed to read JSON file: {str(e)}")
            return {}
    
    def _save_to_json(self, data: Dict[str, dict]) -> bool:
        """Save terms to JSON file"""
        try:
            with open(JSON_FALLBACK_FILE, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            logger.error(f"Failed to save JSON file: {str(e)}")
            return False
    
    def _add_term_to_json(self, canonical_term: str, variations: List[str], 
                         weight: str, category: str) -> Tuple[bool, str]:
        """Add a new term to JSON file"""
        terms = self._get_all_from_json()
        
        if canonical_term in terms:
            return False, f"Term '{canonical_term}' already exists"
        
        terms[canonical_term] = {
            'variations': variations or [],
            'weight': weight,
            'category': category
        }
        
        if self._save_to_json(terms):
            return True, f"Successfully added term '{canonical_term}'"
        else:
            return False, "Failed to save to JSON file"
    
    def _add_variation_to_json(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """Add a variation to an existing term in JSON file"""
        terms = self._get_all_from_json()
        
        if canonical_term not in terms:
            return False, f"Term '{canonical_term}' not found"
        
        variations = terms[canonical_term].get('variations', [])
        if variation.lower() in [v.lower() for v in variations]:
            return False, f"Variation '{variation}' already exists"
        
        variations.append(variation)
        terms[canonical_term]['variations'] = variations
        
        if self._save_to_json(terms):
            return True, f"Successfully added variation '{variation}'"
        else:
            return False, "Failed to save to JSON file"
    
    def _update_term_in_json(self, term_id: str, updates: dict) -> Tuple[bool, str]:
        """Update an existing term in JSON file"""
        terms = self._get_all_from_json()
        
        # Find term (case-insensitive)
        canonical_term = None
        for key in terms.keys():
            if key.lower() == term_id.lower():
                canonical_term = key
                break
        
        if not canonical_term:
            return False, f"Term '{term_id}' not found"
        
        # Apply updates
        for key, value in updates.items():
            if key == 'canonical_term' and value != canonical_term:
                # Rename term
                terms[value] = terms.pop(canonical_term)
                canonical_term = value
            else:
                terms[canonical_term][key] = value
        
        if self._save_to_json(terms):
            return True, f"Successfully updated term"
        else:
            return False, "Failed to save to JSON file"
    
    def _delete_term_from_json(self, term_id: str) -> Tuple[bool, str]:
        """Delete a term from JSON file"""
        terms = self._get_all_from_json()
        
        # Find term (case-insensitive)
        canonical_term = None
        for key in terms.keys():
            if key.lower() == term_id.lower():
                canonical_term = key
                break
        
        if not canonical_term:
            return False, f"Term '{term_id}' not found"
        
        del terms[canonical_term]
        
        if self._save_to_json(terms):
            return True, f"Successfully deleted term"
        else:
            return False, "Failed to save to JSON file"
    
    def _delete_variation_from_json(self, canonical_term: str, variation: str) -> Tuple[bool, str]:
        """Delete a variation from a term in JSON file"""
        terms = self._get_all_from_json()
        
        if canonical_term not in terms:
            return False, f"Term '{canonical_term}' not found"
        
        variations = terms[canonical_term].get('variations', [])
        original_count = len(variations)
        variations = [v for v in variations if v.lower() != variation.lower()]
        
        if len(variations) == original_count:
            return False, f"Variation '{variation}' not found"
        
        terms[canonical_term]['variations'] = variations
        
        if self._save_to_json(terms):
            return True, f"Successfully deleted variation '{variation}'"
        else:
            return False, "Failed to save to JSON file"

# Singleton instance
_storage = None

def get_storage() -> MedicalTerminologyStorage:
    """Get or create the storage singleton"""
    global _storage
    if _storage is None:
        _storage = MedicalTerminologyStorage()
    return _storage
