#!/usr/bin/env python3

import yaml
import boto3
import sys
import os

CONFIG_FILE = ".bedrock_agentcore.yaml"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        print(f"Error: {CONFIG_FILE} not found")
        sys.exit(1)
    
    with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)

def extract_role_name(role_arn):
    return role_arn.split('/')[-1] if role_arn and role_arn != 'null' else None

def delete_iam_role(iam_client, role_name):
    try:
        # Detach managed policies
        policies = iam_client.list_attached_role_policies(RoleName=role_name)
        for policy in policies['AttachedPolicies']:
            iam_client.detach_role_policy(RoleName=role_name, PolicyArn=policy['PolicyArn'])
        
        # Delete inline policies
        inline_policies = iam_client.list_role_policies(RoleName=role_name)
        for policy_name in inline_policies['PolicyNames']:
            iam_client.delete_role_policy(RoleName=role_name, PolicyName=policy_name)
        
        iam_client.delete_role(RoleName=role_name)
    except Exception as e:
        print(f"Failed to delete role {role_name}: {e}")

def main():
    config = load_config()
    
    default_agent = config['default_agent']
    agent_config = config['agents'][default_agent]
    
    region = agent_config['aws']['region']
    runtime_id = agent_config['bedrock_agentcore']['agent_id']
    ecr_repo = agent_config['name']
    codebuild_project = agent_config['codebuild']['project_name']
    source_bucket = agent_config['codebuild']['source_bucket']
    runtime_role = extract_role_name(agent_config['aws']['execution_role'])
    codebuild_role = extract_role_name(agent_config['codebuild']['execution_role'])
    
    print("Deleting AWS resources...")
    
    # Delete Bedrock AgentCore agent
    if runtime_id and runtime_id != 'null':
        try:
            bedrock_client = boto3.client('bedrock-agentcore-control', region_name=region)
            bedrock_client.delete_agent_runtime(agentRuntimeId=runtime_id)
        except Exception as e:
            print(f"Failed to delete agent runtime: {e}")
    
    # Delete ECR repository
    if ecr_repo and ecr_repo != 'null':
        try:
            ecr_client = boto3.client('ecr', region_name=region)
            ecr_client.delete_repository(repositoryName=f"bedrock-agentcore-{ecr_repo}", force=True)
        except Exception as e:
            print(f"Failed to delete ECR repository: {e}")
    
    # Delete CodeBuild project
    if codebuild_project and codebuild_project != 'null':
        try:
            codebuild_client = boto3.client('codebuild', region_name=region)
            codebuild_client.delete_project(name=codebuild_project)
        except Exception as e:
            print(f"Failed to delete CodeBuild project: {e}")
    
    # Delete S3 bucket
    if source_bucket and source_bucket != 'null':
        try:
            s3_client = boto3.client('s3', region_name=region)
            s3_resource = boto3.resource('s3', region_name=region)
            bucket = s3_resource.Bucket(source_bucket)
            bucket.objects.all().delete()
            s3_client.delete_bucket(Bucket=source_bucket)
        except Exception as e:
            print(f"Failed to delete S3 bucket: {e}")
    
    # Delete IAM roles
    iam_client = boto3.client('iam')
    
    if runtime_role:
        delete_iam_role(iam_client, runtime_role)
    
    if codebuild_role and codebuild_role != runtime_role:
        delete_iam_role(iam_client, codebuild_role)
    
    print("Cleanup completed!")

if __name__ == "__main__":
    main()
