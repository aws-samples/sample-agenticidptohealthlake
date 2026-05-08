"""
SNS Tools for Strands Agent Framework

This module provides tool functions decorated with @tool for SNS operations
that can be used with the Strands agent framework.
"""

from strands import tool
from typing import Dict, Any, Optional
from sns_utils import create_sns_manager, send_quick_notification, notify_document_processing
import json
import logging
import time

# Configure logging
logger = logging.getLogger(__name__)


@tool
def send_sns_notification(
    message: str,
    subject: Optional[str] = None,
    message_attributes: str = "{}",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a notification to the SNS topic.
    
    Args:
        message: Message content
        subject: Message subject (optional)
        message_attributes: JSON string of additional message attributes (optional)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status and message ID
    """
    start_time = time.time()
    message_length = len(message)
    logger.info(f"Sending SNS notification - Subject: {subject or 'None'}, "
                f"Message length: {message_length}, Topic: {topic_arn or 'from_env'}")
    
    try:
        # Validate and parse message attributes
        try:
            attributes = json.loads(message_attributes) if message_attributes != "{}" else None
            if attributes:
                logger.info(f"Message attributes provided: {len(attributes)} attributes")
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON in message_attributes: {str(e)}")
            return {"error": f"Invalid JSON in message_attributes: {str(e)}", "success": False}
        
        # Log message preview (first 100 characters)
        message_preview = message[:100] + "..." if len(message) > 100 else message
        logger.info(f"Message preview: {message_preview}")
        
        manager = create_sns_manager(topic_arn)
        logger.info("SNS manager created successfully")
        
        result = manager.send_notification(message, subject, attributes)
        execution_time = time.time() - start_time
        
        if result.get('success'):
            message_id = result.get('message_id', 'unknown')
            logger.info(f"SNS notification sent successfully in {execution_time:.2f}s - "
                       f"MessageId: {message_id}, Length: {message_length}")
        else:
            logger.error(f"Failed to send SNS notification in {execution_time:.2f}s - "
                        f"Error: {result.get('error', 'unknown')}")
        
        return result
        
    except Exception as e:
        execution_time = time.time() - start_time
        logger.error(f"Exception in send_sns_notification after {execution_time:.2f}s: {str(e)}")
        return {"error": f"Notification error: {str(e)}", "success": False}


@tool
def send_structured_sns_notification(
    event_type: str,
    event_data: str,
    severity: str = "INFO",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a structured notification with standardized format.
    
    Args:
        event_type: Type of event (e.g., 'document_processed', 'error_occurred')
        event_data: JSON string of event data
        severity: Severity level (INFO, WARNING, ERROR)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status
    """
    try:
        data = json.loads(event_data)
        manager = create_sns_manager(topic_arn)
        return manager.send_structured_notification(event_type, data, severity)
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON in event_data: {str(e)}", "success": False}
    except Exception as e:
        return {"error": f"Notification error: {str(e)}", "success": False}


@tool
def notify_document_processing_status(
    document_id: str,
    processing_type: str,
    status: str,
    details: str = "{}",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a document processing notification.
    
    Args:
        document_id: Document identifier
        processing_type: Type of processing (e.g., 'bda', 'fhir_conversion')
        status: Processing status (started, completed, failed)
        details: JSON string of additional processing details (optional)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status
    """
    try:
        details_dict = json.loads(details) if details != "{}" else None
        manager = create_sns_manager(topic_arn)
        
        event_data = {
            "document_id": document_id,
            "processing_type": processing_type,
            "status": status
        }
        
        if details_dict:
            event_data["details"] = details_dict
        
        severity = "ERROR" if status == "failed" else "INFO"
        event_type = f"document_{status}"
        
        return manager.send_structured_notification(event_type, event_data, severity)
        
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON in details: {str(e)}", "success": False}
    except Exception as e:
        return {"error": f"Notification error: {str(e)}", "success": False}


@tool
def notify_healthlake_operation(
    operation: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    status: str = "completed",
    details: str = "{}",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a HealthLake operation notification.
    
    Args:
        operation: HealthLake operation (create, read, update, delete, search)
        resource_type: FHIR resource type
        resource_id: Resource ID (optional)
        status: Operation status
        details: JSON string of additional operation details (optional)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status
    """
    try:
        details_dict = json.loads(details) if details != "{}" else None
        manager = create_sns_manager(topic_arn)
        
        event_data = {
            "operation": operation,
            "resource_type": resource_type,
            "status": status
        }
        
        if resource_id:
            event_data["resource_id"] = resource_id
        
        if details_dict:
            event_data["details"] = details_dict
        
        severity = "ERROR" if status == "failed" else "INFO"
        event_type = f"healthlake_{operation}"
        
        return manager.send_structured_notification(event_type, event_data, severity)
        
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON in details: {str(e)}", "success": False}
    except Exception as e:
        return {"error": f"Notification error: {str(e)}", "success": False}


@tool
def notify_error_occurred(
    error_type: str,
    error_message: str,
    context: str = "{}",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send an error notification.
    
    Args:
        error_type: Type of error
        error_message: Error message
        context: JSON string of additional error context (optional)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status
    """
    try:
        context_dict = json.loads(context) if context != "{}" else None
        manager = create_sns_manager(topic_arn)
        
        event_data = {
            "error_type": error_type,
            "error_message": error_message
        }
        
        if context_dict:
            event_data["context"] = context_dict
        
        return manager.send_structured_notification("error_occurred", event_data, "ERROR")
        
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON in context: {str(e)}", "success": False}
    except Exception as e:
        return {"error": f"Notification error: {str(e)}", "success": False}


@tool
def send_quick_sns_notification(
    message: str,
    subject: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a quick notification using default configuration.
    
    Args:
        message: Message content
        subject: Message subject (optional)
    
    Returns:
        dict: Send result
    """
    try:
        return send_quick_notification(message, subject)
    except Exception as e:
        return {"error": f"Quick notification error: {str(e)}", "success": False}


@tool
def notify_workflow_step(
    workflow_id: str,
    step_name: str,
    step_status: str,
    step_result: str = "{}",
    topic_arn: Optional[str] = None
) -> Dict[str, Any]:
    """
    Send a workflow step notification.
    
    Args:
        workflow_id: Unique workflow identifier
        step_name: Name of the workflow step
        step_status: Status of the step (started, completed, failed)
        step_result: JSON string of step result data (optional)
        topic_arn: SNS topic ARN (optional, uses environment variable)
    
    Returns:
        dict: Send result with success status
    """
    try:
        result_dict = json.loads(step_result) if step_result != "{}" else None
        manager = create_sns_manager(topic_arn)
        
        event_data = {
            "workflow_id": workflow_id,
            "step_name": step_name,
            "step_status": step_status
        }
        
        if result_dict:
            event_data["step_result"] = result_dict
        
        severity = "ERROR" if step_status == "failed" else "INFO"
        event_type = f"workflow_step_{step_status}"
        
        return manager.send_structured_notification(event_type, event_data, severity)
        
    except json.JSONDecodeError as e:
        return {"error": f"Invalid JSON in step_result: {str(e)}", "success": False}
    except Exception as e:
        return {"error": f"Workflow notification error: {str(e)}", "success": False}


# Export all tools for easy importing
__all__ = [
    'send_sns_notification',
    'send_structured_sns_notification',
    'notify_document_processing_status',
    'notify_healthlake_operation',
    'notify_error_occurred',
    'send_quick_sns_notification',
    'notify_workflow_step'
]
