#!/usr/bin/env python3

import json
import sys
import os
sys.path.append('../agentcore')

from healthlake_client import HealthLakeClient

def load_sample_data(datastore_id, input_file, resource_filter=None):
    # Load the BDA output data
    with open(input_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    inference = data['inference_result']
    
    # Create HealthLake client
    client = HealthLakeClient(datastore_id=datastore_id)
    
    # Create Patient resource
    patient = {
        "resourceType": "Patient",
        "name": [{"text": inference['patient_name']}],
        "birthDate": inference['patient_date_of_birth'],
        "address": [{"text": inference['patient_address']}],
        "maritalStatus": {"text": inference['patient_marital_status']}
    }
    
    # Create Insured Patient resource
    insured = {
        "resourceType": "Patient",
        "identifier": [{"value": inference['insured_id_number']}],
        "name": [{"text": inference['insured_name']}],
        "birthDate": inference['insured_date_of_birth'],
        "address": [{"text": inference['insured_address']}]
    }
    
    # Create Practitioner resource for referring physician
    practitioner = {
        "resourceType": "Practitioner",
        "name": [{"text": inference['referring_physician']}],
        "identifier": [{"value": inference['referring_physician_id']}]
    }
    
    # Create Coverage resource
    coverage = {
        "resourceType": "Coverage",
        "status": "active",
        "subscriber": {"display": inference['insured_name']},
        "subscriberId": inference['insured_id_number'],
        "beneficiary": {"display": inference['patient_name']},
        "relationship": {"text": inference['patient_relationship_to_insured']},
        "payor": [{"display": inference['insured_insurance_plan_name']}],
        "class": [{"type": {"text": inference['insurance_program']}, "value": inference['insured_policy_feca_number']}],
        "identifier": [{"value": inference['insured_policy_feca_number']}]
    }
    
    # Create resources in HealthLake
    all_resources = [
        ("Patient", patient),
        ("Insured", insured),
        ("Practitioner", practitioner),
        ("Coverage", coverage)
    ]
    
    # Filter resources if specified
    if resource_filter:
        allowed_resources = [r.strip() for r in resource_filter.split(',')]
        resources = [(name, res) for name, res in all_resources if name in allowed_resources]
    else:
        resources = all_resources
    
    for resource_type, resource in resources:
        result = client.create_resource(resource)
        if result['success']:
            print(f"Created {resource_type}: {result['resource_id']}")
        else:
            print(f"Failed to create {resource_type}: {result['error']}")

if __name__ == "__main__":
    if len(sys.argv) < 3 or len(sys.argv) > 4:
        print("Usage: python load_sampledata.py <datastore_id> <input_file> [resource_filter]")
        print("resource_filter: comma-separated list of resources (Patient,Insured,Practitioner,Coverage)")
        sys.exit(1)
    
    datastore_id = sys.argv[1]
    input_file = sys.argv[2]
    resource_filter = sys.argv[3] if len(sys.argv) == 4 else None
    load_sample_data(datastore_id, input_file, resource_filter)
