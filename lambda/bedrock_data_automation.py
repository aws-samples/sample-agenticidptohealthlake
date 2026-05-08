import asyncio
import json
import os
from typing import Dict, Any, Optional
import boto3
import logging
from botocore.exceptions import ClientError
from typing import Tuple


# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

def get_region() -> str:
    """Get the AWS region from environment variables."""
    return os.environ.get('AWS_REGION') or boto3.Session().region_name

def get_aws_session(region_name=None):
    """Create an AWS session using AWS Profile or default credentials."""
    profile_name = os.environ.get('AWS_PROFILE')
    region = region_name or get_region()

    if profile_name:
        logger.debug(f'Using AWS profile: {profile_name}')
        return boto3.Session(profile_name=profile_name, region_name=region)
    else:
        logger.debug('Using default AWS credential chain')
        return boto3.Session(region_name=region)

def get_s3_client():
    """Get an S3 client."""
    session = get_aws_session()
    return session.client('s3', region_name=get_region())

async def download_from_s3(s3_uri: str) -> Optional[Dict[str, Any]]:
    """Download and parse a JSON file from S3.

    Args:
        s3_uri: The S3 URI to download from.

    Returns:
        The parsed JSON content, or None if the download fails.
    """
    bucket, key = get_bucket_and_key_from_s3_uri(s3_uri)

    s3_client = get_s3_client()
    try:
        response = s3_client.get_object(Bucket=bucket, Key=key)
        content = response['Body'].read().decode('utf-8')
        return json.loads(content)
    except Exception as e:
        raise ValueError(f'Error downloading from S3: {e}')
    
def get_bucket_and_key_from_s3_uri(s3_uri: str) -> Tuple[str, str]:
    """Parse an S3 URI into bucket and key.

    Args:
        s3_uri: The S3 URI to parse.

    Returns:
        A tuple of (bucket, key).
    """
    parts = s3_uri.split('/')
    bucket = parts[2]
    key = '/'.join(parts[3:])
    return bucket, key

def get_bedrock_data_automation_runtime_client():
    """Get Bedrock Data Automation runtime client."""
    session = get_aws_session()
    return session.client('bedrock-data-automation-runtime')

def get_bucket_name():
    """Get bucket name from environment variable."""
    return os.environ.get('DOCUMENT_BUCKET_NAME')

async def invoke_data_automation_and_get_results(
    asset_s3_uri: str, project_arn: Optional[str] = None
) -> Optional[Dict[str, Any]]:
    """Invoke a Bedrock Data Automation job and get the results.

    Args:
        asset_s3_uri: The S3 URI of the asset to process.
        project_arn: The ARN of the project to use. If not provided, uses the environment variable.

    Returns:
        The job results, or None if the job fails.

    Raises:
        ValueError: If the project ARN is not available.
    """
    if not project_arn:
        project_arn = os.environ.get('BDA_PROJECT_ARN')
        if not project_arn:
            raise ValueError("BDA_PROJECT_ARN environment variable not set and no project_arn provided")

    logger.info(f'Using assetUri: {asset_s3_uri} and projectArn: {project_arn}')

    bucket_name = get_bucket_name()
    if not bucket_name:
        raise ValueError("DOCUMENT_BUCKET_NAME environment variable not set")
    
    runtime_client = get_bedrock_data_automation_runtime_client()

    try:
        # Invoke the data automation job
        response = runtime_client.invoke_data_automation_async(
            inputConfiguration={'s3Uri': asset_s3_uri},
            outputConfiguration={'s3Uri': f's3://{bucket_name}/bda-output/'},
            dataAutomationConfiguration={'dataAutomationProjectArn': project_arn},
            dataAutomationProfileArn=os.environ.get("BDA_AUTOMATION_PROFILE_ARN")
        )

        invocation_arn = response.get('invocationArn')
        logger.info(f'Data Automation invoked: {invocation_arn}')

        # Poll for job completion
        max_attempts = 100  # Maximum polling attempts
        attempt = 0
        
        while attempt < max_attempts:
            get_response = runtime_client.get_data_automation_status(invocationArn=invocation_arn)
            status = get_response.get('status')

            if status != 'InProgress':
                break

            # Wait before polling again
            await asyncio.sleep(3)
            attempt += 1

        if attempt >= max_attempts:
            raise ValueError(f'Data Automation job timed out after {max_attempts} attempts')

        logger.info(f'Data Automation completed: {get_response}')

        if status != 'Success':
            raise ValueError(f'Data Automation failed: {get_response}')
        
        output_uri = get_response['outputConfiguration']['s3Uri']
        job_metadata = await download_from_s3(output_uri)

        # Extract output paths
        standard_output_uri = None
        custom_output_uri = None

        if job_metadata is not None:
            try:
                standard_output_uri = job_metadata['output_metadata'][0]['segment_metadata'][0].get(
                    'standard_output_path'
                )
            except (KeyError, IndexError):
                standard_output_uri = None

            try:
                custom_output_uri = job_metadata['output_metadata'][0]['segment_metadata'][0].get(
                    'custom_output_path'
                )
            except (KeyError, IndexError):
                custom_output_uri = None

        if not standard_output_uri and not custom_output_uri:
            raise ValueError('Data Automation failed. No standard or custom output found')

        result: Dict[str, Optional[Dict[str, Any]]] = {
            'invocationArn': invocation_arn,
            'standardOutput': None,
            'customOutput': None,
        }

        if standard_output_uri:
            standard_output = await download_from_s3(standard_output_uri)
            if standard_output is not None:
                result['standardOutput'] = standard_output

        if custom_output_uri:
            custom_output = await download_from_s3(custom_output_uri)
            if custom_output is not None:
                result['customOutput'] = custom_output

        return result


        # Return the complete response which includes output configuration
        # return {
        #     'invocationArn': invocation_arn,
        #     'status': status,
        #     'response': get_response
        # }

    except ClientError as e:
        logger.error(f"AWS Client Error in Data Automation: {str(e)}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in Data Automation: {str(e)}")
        raise

def process_s3_event_sync(bucket: str, key: str, project_arn: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Synchronous wrapper for processing S3 events with Bedrock Data Automation.
    
    Args:
        bucket: S3 bucket name
        key: S3 object key
        project_arn: Optional project ARN, uses environment variable if not provided
        
    Returns:
        Processing results or None if failed
    """
    try:
        # Create S3 URI from bucket and key
        s3_uri = f's3://{bucket}/{key}'
        
        # Run the async function
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(
                invoke_data_automation_and_get_results(s3_uri, project_arn)
            )
            return result
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Failed to process S3 event for {bucket}/{key}: {str(e)}")
        return None
