"""
SNS Utilities for sending notifications.

This module provides functions for sending notifications via Amazon SNS
for various events in the document processing workflow.
"""

import boto3
import json
import os
from typing import Dict, Any, Optional
from botocore.exceptions import ClientError
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class SNSNotificationManager:
    """
    Manager class for SNS notification operations.
    """
    
    def __init__(self, topic_arn: Optional[str] = None, region: Optional[str] = None):
        """
        Initialize SNS notification manager.
        
        Args:
            topic_arn: SNS topic ARN (defaults to environment variable)
            region: AWS region (defaults to environment variable)
        """
        self.topic_arn = topic_arn or os.environ.get('SNS_TOPIC_ARN')
        self.region = region or os.environ.get('AWS_REGION') or boto3.Session().region_name
        
        if not self.topic_arn:
            raise ValueError("Topic ARN must be provided or set in SNS_TOPIC_ARN environment variable")
        
        self.sns_client = boto3.client('sns', region_name=self.region)
    
    def send_notification(
        self,
        message: str,
        subject: Optional[str] = None,
        message_attributes: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Send a notification to the SNS topic.
        
        Args:
            message: Message content
            subject: Message subject (optional)
            message_attributes: Additional message attributes (optional)
            
        Returns:
            dict: Send result with success status and message ID
        """
        try:
            publish_args = {
                'TopicArn': self.topic_arn,
                'Message': message
            }
            
            if subject:
                publish_args['Subject'] = subject
            
            if message_attributes:
                # Convert message attributes to SNS format
                sns_attributes = {}
                for key, value in message_attributes.items():
                    if isinstance(value, str):
                        sns_attributes[key] = {'DataType': 'String', 'StringValue': value}
                    elif isinstance(value, (int, float)):
                        sns_attributes[key] = {'DataType': 'Number', 'StringValue': str(value)}
                    else:
                        sns_attributes[key] = {'DataType': 'String', 'StringValue': json.dumps(value)}
                
                publish_args['MessageAttributes'] = sns_attributes
            
            response = self.sns_client.publish(**publish_args)
            
            return {
                "success": True,
                "message_id": response['MessageId'],
                "topic_arn": self.topic_arn,
                "message": "Notification sent successfully"
            }
            
        except ClientError as e:
            return {"error": f"SNS publish error: {str(e)}", "success": False}
        except Exception as e:
            return {"error": f"Unexpected error: {str(e)}", "success": False}
    
    def send_structured_notification(
        self,
        event_type: str,
        data: Dict[str, Any],
        severity: str = "INFO"
    ) -> Dict[str, Any]:
        """
        Send a structured notification with standardized format.
        
        Args:
            event_type: Type of event (e.g., 'document_processed', 'error_occurred')
            data: Event data
            severity: Severity level (INFO, WARNING, ERROR)
            
        Returns:
            dict: Send result with success status
        """
        try:
            notification_data = {
                "timestamp": datetime.utcnow().isoformat(),
                "event_type": event_type,
                "severity": severity,
                "data": data
            }
            
            message = json.dumps(notification_data, indent=2, default=str)
            subject = f"Agent Notification: {event_type} ({severity})"
            
            message_attributes = {
                "event_type": event_type,
                "severity": severity,
                "timestamp": notification_data["timestamp"]
            }
            
            return self.send_notification(message, subject, message_attributes)
            
        except Exception as e:
            return {"error": f"Error creating structured notification: {str(e)}", "success": False}


# Convenience functions
def create_sns_manager(topic_arn: Optional[str] = None, region: Optional[str] = None) -> SNSNotificationManager:
    """
    Create an SNS notification manager with default configuration.
    
    Args:
        topic_arn: SNS topic ARN (optional, uses environment variable)
        region: AWS region (optional, uses environment variable)
        
    Returns:
        SNSNotificationManager instance
    """
    return SNSNotificationManager(topic_arn, region)


def send_quick_notification(message: str, subject: Optional[str] = None) -> Dict[str, Any]:
    """
    Send a quick notification using default configuration.
    
    Args:
        message: Message content
        subject: Message subject (optional)
        
    Returns:
        dict: Send result
    """
    try:
        manager = create_sns_manager()
        return manager.send_notification(message, subject)
    except Exception as e:
        return {"error": f"Failed to send notification: {str(e)}", "success": False}


def notify_document_processing(
    document_id: str,
    processing_type: str,
    status: str,
    details: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Send a document processing notification using default configuration.
    
    Args:
        document_id: Document identifier
        processing_type: Type of processing
        status: Processing status
        details: Additional details
        
    Returns:
        dict: Send result
    """
    try:
        manager = create_sns_manager()
        return manager.send_structured_notification(
            f"document_{status}",
            {
                "document_id": document_id,
                "processing_type": processing_type,
                "status": status,
                "details": details or {}
            },
            "ERROR" if status == "failed" else "INFO"
        )
    except Exception as e:
        return {"error": f"Failed to send processing notification: {str(e)}", "success": False}
