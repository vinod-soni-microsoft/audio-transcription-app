"""
Azure Cosmos DB Configuration and Connection Management
Handles database and container initialization for medical terminology storage.
Supports both key-based and Azure AD authentication.
"""

import os
import logging
from azure.cosmos import CosmosClient, PartitionKey, exceptions
from azure.identity import DefaultAzureCredential
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Cosmos DB Configuration
COSMOS_ENDPOINT = os.getenv('COSMOS_ENDPOINT', '')
COSMOS_KEY = os.getenv('COSMOS_KEY', '')
USE_AZURE_AD = os.getenv('USE_AZURE_AD_FOR_COSMOS', 'false').lower() == 'true'
DATABASE_NAME = os.getenv('COSMOS_DATABASE_NAME', 'MedicalTranscriptionDB')
CONTAINER_NAME = os.getenv('COSMOS_CONTAINER_NAME', 'MedicalTerminology')

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CosmosDBManager:
    """Manages Cosmos DB connection and initialization"""
    
    def __init__(self):
        """Initialize Cosmos DB client and ensure database/container exist"""
        self.client = None
        self.database = None
        self.container = None
        self._initialize_connection()
    
    def _initialize_connection(self):
        """Create Cosmos DB client and initialize database/container"""
        try:
            if not COSMOS_ENDPOINT:
                logger.warning("Cosmos DB endpoint not configured. Using fallback JSON storage.")
                return
            
            # Create Cosmos client with appropriate authentication
            if USE_AZURE_AD or (not COSMOS_KEY):
                # Use Azure AD authentication (DefaultAzureCredential)
                logger.info("Using Azure AD authentication for Cosmos DB")
                credential = DefaultAzureCredential()
                self.client = CosmosClient(COSMOS_ENDPOINT, credential)
            else:
                # Use key-based authentication
                logger.info("Using key-based authentication for Cosmos DB")
                self.client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
            
            logger.info(f"Connected to Cosmos DB: {COSMOS_ENDPOINT}")
            
            # Create database if not exists
            self.database = self.client.create_database_if_not_exists(id=DATABASE_NAME)
            logger.info(f"Database ready: {DATABASE_NAME}")
            
            # Create container if not exists with partition key
            # Note: Serverless accounts don't use offer_throughput parameter
            self.container = self.database.create_container_if_not_exists(
                id=CONTAINER_NAME,
                partition_key=PartitionKey(path="/category")
            )
            logger.info(f"Container ready: {CONTAINER_NAME}")
            
        except exceptions.CosmosHttpResponseError as e:
            logger.error(f"Failed to initialize Cosmos DB: {e.message}")
            logger.warning("Falling back to JSON file storage")
        except Exception as e:
            logger.error(f"Unexpected error initializing Cosmos DB: {str(e)}")
            logger.warning("Falling back to JSON file storage")
    
    def is_connected(self):
        """Check if Cosmos DB connection is active"""
        return self.client is not None and self.container is not None
    
    def get_container(self):
        """Get the container instance"""
        return self.container
    
    def test_connection(self):
        """Test the connection by querying the container"""
        try:
            if not self.is_connected():
                return False, "Not connected to Cosmos DB"
            
            # Simple query to test connection
            query = "SELECT VALUE COUNT(1) FROM c"
            items = list(self.container.query_items(
                query=query,
                enable_cross_partition_query=True
            ))
            count = items[0] if items else 0
            
            return True, f"Connected. {count} items in container."
        except Exception as e:
            return False, f"Connection test failed: {str(e)}"

# Singleton instance
_cosmos_manager = None

def get_cosmos_manager():
    """Get or create the Cosmos DB manager singleton"""
    global _cosmos_manager
    if _cosmos_manager is None:
        _cosmos_manager = CosmosDBManager()
    return _cosmos_manager

def initialize_default_data():
    """Initialize container with default medical terminology if empty"""
    manager = get_cosmos_manager()
    
    if not manager.is_connected():
        logger.info("Cosmos DB not connected. Skipping default data initialization.")
        return
    
    try:
        container = manager.get_container()
        
        # Check if container is empty
        query = "SELECT VALUE COUNT(1) FROM c"
        count = list(container.query_items(
            query=query,
            enable_cross_partition_query=True
        ))[0]
        
        if count > 0:
            logger.info(f"Container already has {count} items. Skipping initialization.")
            return
        
        # Default medical terminology
        default_terms = [
            {
                'id': 'apoquel',
                'canonical_term': 'Apoquel',
                'variations': ['equil', 'equell', 'equel', 'a quill', 'apoquil', 'aquil', 'elkwell', 'apocwell'],
                'weight': 'high',
                'category': 'medication',
                'description': 'Oclacitinib - Antipruritic medication for dogs',
                'created_at': None,
                'updated_at': None
            },
            {
                'id': 'prednisone',
                'canonical_term': 'prednisone',
                'variations': ['predisone', 'prednison', 'prednizone'],
                'weight': 'high',
                'category': 'medication',
                'description': 'Corticosteroid for inflammation',
                'created_at': None,
                'updated_at': None
            },
            {
                'id': 'cytopoint',
                'canonical_term': 'Cytopoint',
                'variations': ['cyto point', 'cytopointe', 'sightpoint'],
                'weight': 'high',
                'category': 'medication',
                'description': 'Lokivetmab - Injectable monoclonal antibody for dogs',
                'created_at': None,
                'updated_at': None
            }
        ]
        
        # Insert default terms
        for term in default_terms:
            container.create_item(body=term)
            logger.info(f"Created default term: {term['canonical_term']}")
        
        logger.info(f"Initialized {len(default_terms)} default medical terms")
        
    except Exception as e:
        logger.error(f"Failed to initialize default data: {str(e)}")

if __name__ == "__main__":
    # Test the connection
    print("Testing Cosmos DB Connection...")
    manager = get_cosmos_manager()
    
    if manager.is_connected():
        success, message = manager.test_connection()
        print(f"✅ {message}" if success else f"❌ {message}")
        
        # Initialize default data
        print("\nInitializing default data...")
        initialize_default_data()
    else:
        print("❌ Failed to connect to Cosmos DB. Check your .env configuration.")
