#!/usr/bin/env python3

import sys
import os
sys.path.append('../agentcore')

from healthlake_client import HealthLakeClient

def empty_healthlake(datastore_id):
    # Create HealthLake client
    client = HealthLakeClient(datastore_id=datastore_id)
    
    # Common FHIR resource types to delete
    resource_types = [
        "Patient",
        "Organization", 
        "Coverage",
        "Observation",
        "Encounter",
        "Practitioner",
        "Condition",
        "Procedure",
        "MedicationRequest",
        "DiagnosticReport",
        "AllergyIntolerance",
        "Immunization",
        "Claim"
    ]
    
    for resource_type in resource_types:
        print(f"Deleting all {resource_type} resources...")
        
        # List all resources of this type
        result = client.list_resources(resource_type, count=100)
        
        if result['success']:
            resources = result.get('resources', [])
            print(f"Found {len(resources)} {resource_type} resources")
            
            # Delete each resource
            for resource in resources:
                resource_id = resource.get('id')
                if resource_id:
                    delete_result = client.delete_resource(resource_type, resource_id)
                    if delete_result['success']:
                        print(f"Deleted {resource_type}/{resource_id}")
                    else:
                        print(f"Failed to delete {resource_type}/{resource_id}: {delete_result['error']}")
        else:
            print(f"Failed to list {resource_type} resources: {result['error']}")
    
    print("HealthLake cleanup completed")

if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python empty_healthlake.py <datastore_id>")
        sys.exit(1)
    
    datastore_id = sys.argv[1]
    empty_healthlake(datastore_id)
