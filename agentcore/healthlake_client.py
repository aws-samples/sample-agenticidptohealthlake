"""
AWS HealthLake Client Module

This module provides a comprehensive interface for interacting with AWS HealthLake,
including full CRUD operations (Create, Read, Update, Delete) and search functionality.
"""

import json
import boto3
import requests
import os
import logging
import time
from typing import Dict, Any, List, Optional, Union
from botocore.exceptions import ClientError
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest

# Configure logging
logger = logging.getLogger(__name__)


class HealthLakeClient:
    """
    A client for interacting with AWS HealthLake FHIR R4 API.
    
    This client provides methods for creating, reading, updating, deleting,
    and searching FHIR resources in an AWS HealthLake datastore.
    """
    
    def __init__(
        self,
        datastore_id: str,
        region: str = None,
        profile: str = None
    ):
        """
        Initialize the HealthLake client.
        
        Args:
            datastore_id: The HealthLake datastore ID (required)
            profile: AWS profile name (optional)
        """
        if not datastore_id:
            raise ValueError("datastore_id is required")
        
        self.datastore_id = datastore_id
        self.profile = profile

        if region:
            self.region = region
        else:
            self.region = os.environ.get('AWS_REGION') or boto3.Session().region_name
        
        # Create boto3 session
        if profile:
            self.session = boto3.Session(profile_name=profile)
        else:
            self.session = boto3.Session()
        
        self.credentials = self.session.get_credentials()
        self.base_url = f"https://healthlake.{self.region}.amazonaws.com/datastore/{datastore_id}/r4"
    
    def _make_signed_request(
        self,
        method: str,
        url: str,
        data: Optional[str] = None,
        params: Optional[Dict] = None
    ) -> requests.Response:
        """
        Make a signed HTTP request to HealthLake API.
        
        Args:
            method: HTTP method (GET, POST, PUT, DELETE)
            url: Full URL for the request
            data: Request body data (for POST/PUT)
            params: Query parameters
            
        Returns:
            requests.Response object
        """
        headers = {
            'Content-Type': 'application/fhir+json',
            'Accept': 'application/fhir+json'
        }
        
        # Create AWS request for signing
        request = AWSRequest(
            method=method,
            url=url,
            data=data,
            headers=headers,
            params=params
        )
        
        # Sign the request with SigV4
        SigV4Auth(self.credentials, 'healthlake', self.region).add_auth(request)
        
        # Make the HTTP request
        res = requests.request(
            method=method,
            url=request.url,
            data=request.body,
            headers=dict(request.headers),
            params=params,
            timeout=30
        )
        res.raise_for_status()
        return res
    
    def create_resource(self, fhir_resource: Union[str, Dict]) -> Dict[str, Any]:
        """
        Create a new FHIR resource in HealthLake.
        
        Args:
            fhir_resource: FHIR resource as JSON string or dictionary
            
        Returns:
            dict: Response containing success status and resource details
        """
        try:
            # Parse the FHIR resource
            if isinstance(fhir_resource, str):
                resource_data = json.loads(fhir_resource)
            else:
                resource_data = fhir_resource
            
            # Validate resource type
            resource_type = resource_data.get('resourceType')
            if not resource_type:
                return {"error": "FHIR resource must have a 'resourceType' field", "success": False}
            
            # Construct URL
            url = f"{self.base_url}/{resource_type}"
            
            # Make request
            response = self._make_signed_request(
                method='POST',
                url=url,
                data=json.dumps(resource_data)
            )
            
            if response.status_code in [200, 201]:
                response_data = response.json() if response.content else {}
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "resource_id": response_data.get('id'),
                    "resource_type": resource_type,
                    "version_id": response_data.get('meta', {}).get('versionId'),
                    "response": response_data
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON: {str(e)}", "success": False}
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def read_resource(self, resource_type: str, resource_id: str) -> Dict[str, Any]:
        """
        Read a specific FHIR resource by ID.
        
        Args:
            resource_type: FHIR resource type (e.g., 'Patient', 'Observation')
            resource_id: The resource ID
            
        Returns:
            dict: Response containing the resource data or error
        """
        try:
            url = f"{self.base_url}/{resource_type}/{resource_id}"
            
            response = self._make_signed_request(method='GET', url=url)
            
            if response.status_code == 200:
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "resource": response.json()
                }
            elif response.status_code == 404:
                return {
                    "error": f"Resource not found: {resource_type}/{resource_id}",
                    "success": False,
                    "status_code": response.status_code
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def update_resource(self, resource_type: str, resource_id: str, fhir_resource: Union[str, Dict]) -> Dict[str, Any]:
        """
        Update an existing FHIR resource.
        
        Args:
            resource_type: FHIR resource type
            resource_id: The resource ID to update
            fhir_resource: Updated FHIR resource as JSON string or dictionary
            
        Returns:
            dict: Response containing success status and updated resource details
        """
        try:
            # Parse the FHIR resource
            if isinstance(fhir_resource, str):
                resource_data = json.loads(fhir_resource)
            else:
                resource_data = fhir_resource
            
            # Ensure the resource has the correct ID and type
            resource_data['id'] = resource_id
            resource_data['resourceType'] = resource_type
            
            # Construct URL
            url = f"{self.base_url}/{resource_type}/{resource_id}"
            
            # Make request
            response = self._make_signed_request(
                method='PUT',
                url=url,
                data=json.dumps(resource_data)
            )
            
            if response.status_code in [200, 201]:
                response_data = response.json() if response.content else {}
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "resource_id": resource_id,
                    "resource_type": resource_type,
                    "version_id": response_data.get('meta', {}).get('versionId'),
                    "response": response_data
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except json.JSONDecodeError as e:
            return {"error": f"Invalid JSON: {str(e)}", "success": False}
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def delete_resource(self, resource_type: str, resource_id: str) -> Dict[str, Any]:
        """
        Delete a FHIR resource.
        
        Args:
            resource_type: FHIR resource type
            resource_id: The resource ID to delete
            
        Returns:
            dict: Response containing success status
        """
        try:
            url = f"{self.base_url}/{resource_type}/{resource_id}"
            
            response = self._make_signed_request(method='DELETE', url=url)
            
            if response.status_code in [200, 204]:
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "message": f"Resource {resource_type}/{resource_id} deleted successfully"
                }
            elif response.status_code == 404:
                return {
                    "error": f"Resource not found: {resource_type}/{resource_id}",
                    "success": False,
                    "status_code": response.status_code
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def search_resources(
        self,
        resource_type: str,
        search_params: Optional[Dict[str, str]] = None,
        count: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Search for FHIR resources using search parameters.
        
        Args:
            resource_type: FHIR resource type to search
            search_params: Dictionary of search parameters (e.g., {'name': 'John', 'birthdate': '1990-01-01'})
            count: Maximum number of results to return
            
        Returns:
            dict: Response containing search results
        """
        try:
            url = f"{self.base_url}/{resource_type}"
            params = search_params or {}
            
            if count:
                params['_count'] = str(count)
            
            response = self._make_signed_request(method='GET', url=url, params=params)
            
            if response.status_code == 200:
                bundle = response.json()
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "total": bundle.get('total', 0),
                    "resources": [entry.get('resource') for entry in bundle.get('entry', [])]
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def list_resources(self, resource_type: str, count: Optional[int] = 10) -> Dict[str, Any]:
        """
        List all resources of a specific type (with optional limit).
        
        Args:
            resource_type: FHIR resource type to list
            count: Maximum number of results to return (default: 10)
            
        Returns:
            dict: Response containing list of resources
        """
        return self.search_resources(resource_type, count=count)
    
    def get_resource_history(self, resource_type: str, resource_id: str) -> Dict[str, Any]:
        """
        Get the version history of a specific resource.
        
        Args:
            resource_type: FHIR resource type
            resource_id: The resource ID
            
        Returns:
            dict: Response containing resource history
        """
        try:
            url = f"{self.base_url}/{resource_type}/{resource_id}/_history"
            
            response = self._make_signed_request(method='GET', url=url)
            
            if response.status_code == 200:
                bundle = response.json()
                return {
                    "success": True,
                    "status_code": response.status_code,
                    "total": bundle.get('total', 0),
                    "versions": [entry.get('resource') for entry in bundle.get('entry', [])],
                    "bundle": bundle
                }
            else:
                return {
                    "error": f"HTTP {response.status_code}: {response.text}",
                    "success": False,
                    "status_code": response.status_code
                }
                
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
