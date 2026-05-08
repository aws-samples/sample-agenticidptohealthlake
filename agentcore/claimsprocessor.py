import json
from strands import Agent, tool
from strands_tools import calculator, current_time
from typing import Dict, Any, Optional, List
import boto3
from strands.models import BedrockModel
from healthlake_client import HealthLakeClient
import os
import logging

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Import the AgentCore SDK
from bedrock_agentcore.runtime import BedrockAgentCoreApp

SYSTEM_PROMPT = """
You are a healthcare claims processor well versed in FHIR (Fast Healthcare Interoperability Resources) and processing claims documents after they've been scanned through OCR.
When using or search any resources referring to individual's name, use the text attribute and lastname, firstname syntax.
"""

# Create an AgentCore app
app = BedrockAgentCoreApp()

# Create a Bedrock model with the custom session
bedrock_model = BedrockModel(
    model_id="us.anthropic.claude-sonnet-4-6",
    region_name=os.environ.get('AWS_REGION') or boto3.Session().region_name
)

@tool
def create_fhir_claim(fhir_claim: str) -> Dict[str, Any]:
    """Create a new FHIR Claim resource in AWS HealthLake."""

    logger.info("create_fhir_claim tool call")

    try:
        claim_data = json.loads(fhir_claim)
        if claim_data.get('resourceType') != 'Claim':
            return {"error": "Resource must be of type 'Claim'", "success": False}
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON: {str(e)}", "success": False}
    
    client = HealthLakeClient(datastore_id=current_datastore_id)
    return client.create_resource(fhir_claim)

@tool
def search_fhir_resources(resource_type: str, search_params: str = "{}", count: int = 5) -> Dict[str, Any]:
    """Search for FHIR resources in AWS HealthLake using search parameters."""

    logger.info("search_fhir_resource tool call")

    try:
        params = json.loads(search_params) if search_params != "{}" else None
    except json.JSONDecodeError:
        return {"error": "Invalid JSON in search_params", "success": False}
    
    client = HealthLakeClient(datastore_id=current_datastore_id)
    return client.search_resources(resource_type, params, count)

# Global variable to store datastore_id
current_datastore_id = None

agent = Agent(
    model=bedrock_model,
    system_prompt=SYSTEM_PROMPT,
    tools=[
        create_fhir_claim,
        search_fhir_resources,
    ]
)

# Specify the entry point function invoking the agent
@app.entrypoint
def invoke(payload):
    """Handler for agent invocation"""

    logger.info("Invoked for payload" )
    print("Invoked for payload" )
    print(payload)
    global current_datastore_id
    
    bda_custom_output = payload.get("customOutput", {})
    current_datastore_id = payload.get("datastore_id")
    
    if not current_datastore_id:
        return {"error": "datastore_id is required in payload", "success": False}

    # extract insured's details
    insured_id = bda_custom_output.get("inference_result", {}).get("insured_id_number", "unknown")
    agent.tool.search_fhir_resources(resource_type="Patient", search_params='{"identifier": "' + insured_id + '"}')

    # extract patient details for reference
    patient_dob = bda_custom_output.get("inference_result", {}).get("patient_date_of_birth", "unknown")
    agent.tool.search_fhir_resources(resource_type="Patient", search_params='{"birthdate": "' + patient_dob + '"}')

    # practioner
    referring_physician_id = bda_custom_output.get("inference_result", {}).get("referring_physician_id", "unknown")
    agent.tool.search_fhir_resources(resource_type="Practitioner", search_params='{"identifier": "' + referring_physician_id + '"}')

    # coverage
    insured_policy_feca_number = bda_custom_output.get("inference_result", {}).get("insured_policy_feca_number", "unknown")
    agent.tool.search_fhir_resources(resource_type="Coverage", search_params='{"identifier": "' + insured_policy_feca_number + '"}')

    agent("""Identify the insured resource, first by looking at prior tool calls. 
          If there is no match, try two more attempts to find a match by using different search parameters from the claim json.
          Focus on high confidence score attributes and report how you found the match. 
          You cannot do a search without parameters. Claim JSON: """ + json.dumps(bda_custom_output))
    
    agent("""Identify the patient resource, first by looking at prior tool calls.
          If there is no match, try two more attempts to find a match by using different search parameters from the claim json. 
          Focus on high confidence score attributes and report how you found the match. You cannot do a search without parameters.""")
    
    agent("""Identify the practitioner resource, first by looking at prior tool calls.
          If there is no match, try two more attempts to find a match by using different search parameters from the claim json. 
          Focus on high confidence score attributes and report how you found the match. You cannot do a search without parameters.""")
    
    agent("""Identify the coverage resource, first by looking at prior tool calls. 
          If there is no match, try two more attempts to find a match by using different search parameters from the claim json.
          Focus on high confidence score attributes and report how you found the match. You cannot do a search without parameters.""")
    
    agent("""If you were able to find proper matches for all four resources, create a FHIR claim.
          If matches are not found, just describe why you cannot create the FHIR claim.
          You cannot create a claim without proper references to the insured, patient, practitioner, and coverage resources.""")
    
    response=agent("""Create a summary report in JSON with no preamble that has the following attributes: 
                   status (true if claim was created, false otherwise), 
                   claimID (the claim identifier if it was created),
                   submitterResponse (a human friendly report to the submitter on the status of their claim), 
                   processorResponse (a detailed reporting on your actions for review, including any discrepancies or additional searches performed)""")
    
    result = {}
    result['response'] = str(response)
    result['messages'] = agent.messages
    return(result)

if __name__ == "__main__":
    app.run()
