"""
Lambda package for AWS HealthLake integration with BDA (Bedrock Data Automation).

This package provides:
- HealthLake client and tools for CRUD operations
- S3 utilities and tools for document storage
- DocumentDB utilities and tools for metadata tracking
- SNS utilities and tools for notifications
- Main application logic for document processing and FHIR resource management
"""

from .healthlake_client import HealthLakeClient, create_healthlake_client
from .healthlake_tools import *
from .s3_utils import S3DocumentManager, create_s3_manager
from .s3_tools import *
from .documentdb_utils import DocumentDBManager, create_documentdb_manager
from .documentdb_tools import *
from .sns_utils import SNSNotificationManager, create_sns_manager
from .sns_tools import *
from .bda_app import main, get_current_time
from .agent_handler import handler

__version__ = "1.0.0"
__all__ = [
    # Core classes
    'HealthLakeClient',
    'S3DocumentManager', 
    'DocumentDBManager',
    'SNSNotificationManager',
    
    # Factory functions
    'create_healthlake_client',
    'create_s3_manager',
    'create_documentdb_manager',
    'create_sns_manager',
    
    # Main functions
    'main',
    'get_current_time',
    'handler'
]
