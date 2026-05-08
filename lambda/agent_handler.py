from typing import Dict, Any
import json
import boto3
import os
import traceback
import logging
from bedrock_data_automation import process_s3_event_sync
from botocore.config import Config

# Configure logging
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# call agentcore
# timeout is important, otherwise boto resubmits when nothing is on the wire
config = Config(read_timeout=os.getenv("AGENTCOREREADTIMEOUT", 300))
agent_core_client = boto3.client('bedrock-agentcore', config=config)
sns_client = boto3.client('sns')

# function to extract json from string
# sometimes model still gives preamble
def extract_json(s):
    start = s.find('{')
    end = s.rfind('}') + 1
    return json.loads(s[start:end])

def filter_geometry_data(result):
    """Filter out geometry data from the result to reduce payload size."""
    if isinstance(result, dict):
        return {k: filter_geometry_data(v) for k, v in result.items() if k != 'geometry'}
    elif isinstance(result, list):
        return [filter_geometry_data(item) for item in result]
    else:
        return result

def resultProcessor(response):
    # Process and print the response
    if "text/event-stream" in response.get("contentType", ""):

    # Handle streaming response
      content = []
      for line in response["response"].iter_lines(chunk_size=10):
        if line:
            line = line.decode("utf-8")
            if line.startswith("data: "):
                line = line[6:]
                # print(line)
                content.append(line)

      return "\n".join(content)

    elif response.get("contentType") == "application/json":
    # Handle standard JSON response
      content = []
      for chunk in response.get("response", []):
        content.append(chunk)
      return(json.loads(b''.join(content).decode('utf-8')))

def send_error_notification(error_message: str, context_info: dict = None):
    """Send error notification to SNS error topic."""
    try:
        error_topic_arn = os.getenv('ERROR_TOPIC_ARN')
        if error_topic_arn:
            error_data = {
                'error': error_message,
                'timestamp': str(context_info.get('timestamp', 'unknown')),
                'request_id': context_info.get('request_id', 'unknown'),
                'function_name': context_info.get('function_name', 'unknown')
            }
            sns_client.publish(
                TopicArn=error_topic_arn,
                Message=json.dumps(error_data, indent=2),
                Subject='Lambda Function Error'
            )
    except Exception as e:
        logger.error(f"Failed to send error notification: {str(e)}")

def handler(event: Dict[str, Any], context) -> Dict[str, Any]:
    """
    Lambda handler that processes S3 events and runs Bedrock Data Automation.

    Args:
        event: Lambda event containing S3 event data
        context: Lambda context object

    Returns:
        Dict containing processing results
    """
    
    context_info = {
        'request_id': context.aws_request_id,
        'function_name': context.function_name,
        'timestamp': context.get_remaining_time_in_millis()
    }
    
    logger.info(f"Received event: {json.dumps(event, indent=2)}")
    
    try:
        # Check if this is an S3 event
        if 'Records' not in event:
            error_msg = "No Records found in event"
            logger.error(error_msg)
            send_error_notification(error_msg, context_info)
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'Invalid event format - no Records found'})
            }
        
        results = []
        
        # Process each S3 record
        for record in event['Records']:
            if record.get('eventSource') != 'aws:s3':
                logger.warning(f"Skipping non-S3 record: {record.get('eventSource')}")
                continue
            
            # Extract S3 bucket and key
            s3_info = record.get('s3', {})
            bucket_name = s3_info.get('bucket', {}).get('name')
            object_key = s3_info.get('object', {}).get('key')
            
            if not bucket_name or not object_key:
                error_msg = f"Missing bucket name or object key in record: {record}"
                logger.error(error_msg)
                send_error_notification(error_msg, context_info)
                continue
            
            logger.info(f"Processing file: s3://{bucket_name}/{object_key}")
            
            # Process the file with Bedrock Data Automation
            # this polls and waits for completion
            result = filter_geometry_data(process_s3_event_sync(bucket_name, object_key))
            
            if result is None:
                error_msg = f"Bedrock Data Automation failed for {bucket_name}/{object_key}"
                logger.error(error_msg)
                send_error_notification(error_msg, context_info)
                continue

            # Pass in necessary env details
            result['datastore_id'] = os.getenv("HEALTHLAKE_DATASTORE_ID")

            response = agent_core_client.invoke_agent_runtime(
                agentRuntimeArn=os.getenv("AGENTCORE_ARN"),
                runtimeSessionId=context.aws_request_id,
                payload=json.dumps(result).encode())

            processedResponse=resultProcessor(response)
            logger.info(f"Agent Messages: {processedResponse.get('messages', {})}")

            finalresponse=extract_json(processedResponse.get("response", {}))
    
            if finalresponse.get("status", False):
                logger.info(f"Claim created successfully: {finalresponse.get('claimID')}")
     
                sns_topic_arn = os.getenv('SNS_TOPIC_ARN')
                if sns_topic_arn:
                    try:
                        sns_client.publish(
                            TopicArn=sns_topic_arn,
                            Message=str(finalresponse.get("processorResponse", "No processor messages created.")),
                            Subject='Claim Created'
                        )
                        logger.info(f"Published result to SNS topic: {sns_topic_arn}")
                    except Exception as sns_error:
                        error_msg = f"Failed to publish success to SNS: {str(sns_error)}"
                        logger.error(error_msg)
                        send_error_notification(error_msg, context_info)

            else:
                logger.info(f"Claim failed: {finalresponse.get('claimID', '')}")
     
                sns_topic_arn = os.getenv('SNS_TOPIC_ARN')
                if sns_topic_arn:
                    try:
                        sns_client.publish(
                            TopicArn=sns_topic_arn,
                            Message=finalresponse.get("submitterResponse", "No patient messages created."),
                            Subject='Claim Failed'
                        )
                        logger.info(f"Published result to SNS topic: {sns_topic_arn}")
                    except Exception as sns_error:
                        error_msg = f"Failed to publish failure to SNS: {str(sns_error)}"
                        logger.error(error_msg)
                        send_error_notification(error_msg, context_info)

        
        return {
            'statusCode': 200,
            'body': json.dumps(finalresponse)
        }
        
    except Exception as e:
        error_msg = f"Critical error processing event: {str(e)}"
        logger.warning(error_msg)
        logger.warning(traceback.format_exc())
        send_error_notification(f"{error_msg}\n\nStacktrace:\n{traceback.format_exc()}", context_info)
        
        # Re-raise the exception to trigger DLQ
        raise e
