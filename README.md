# AWS CDK and agentcore cli - S3 Triggered Agentic Document Processing

## Introduction

Original taken from: https://github.com/strands-agents/docs/tree/main/docs/examples/cdk/deploy_to_lambda

This is a TypeScript-based CDK (Cloud Development Kit) project that demonstrates how to deploy a Python function to AWS Lambda that is automatically triggered when new files are uploaded to an Simple Storage Service (S3) bucket. The example deploys an agentic intelligent document processing (IDP) solution that processes documents using Amazon Bedrock Data Automation.

## How It Works

1. **File Upload**: When a new file is uploaded to the `input/` folder in the S3 bucket, it automatically triggers the Lambda function
2. **Document Processing**: The Lambda function processes the document using Amazon Bedrock Data Automation
3. **Agent Invocation**: The results are passed to agentcore for processing.
4. **Notifications**: Processing status and results are sent via Simple Notfication Service (SNS) notifications

## Prerequisites

- [AWS CLI](https://aws.amazon.com/cli/) installed and configured
- [Node.js](https://nodejs.org/) (v22.x or later)
- [Python](https://www.python.org/) 3.12 or later
- [jq](https://stedolan.github.io/jq/) for formatting JSON output
- [yq](https://github.com/mikefarah/yq) for extracting items from .bedrock_agentcore.yaml

## Project Structure

- `lib/` - Contains the CDK stack definition in TypeScript
- `bin/` - Contains the CDK app entry point and deployment scripts:
  - `cdk-app.ts` - Main CDK application entry point
  - `package_for_lambda.py` - Python script that packages Lambda code and dependencies into deployment archives
- `lambda/` - Contains the Python Lambda function code
- `packaging/` - Directory used to store Lambda deployment assets and dependencies
- `agentcore/` - Contains the files for loading the agent onto agentcore
- `BDA_blueprints` - Contains blueprint file for processing Health Claim

## Setup and Deployment

1. Install dependencies:

```bash
# Install Node.js dependencies including CDK and TypeScript locally
npm install

# Create a Python virtual environment (optional but recommended)
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install Python dependencies for the local development
pip install -r requirements.txt
# Install Python dependencies for lambda with correct architecture
pip install -r requirements.txt --python-version 3.12 --platform manylinux2014_aarch64 --target ./packaging/_dependencies --only-binary=:all:
```

2. Setup agentcore

```bash
cd agentcore
agentcore configure --region $AWS_REGION --entrypoint claimsprocessor.py #accept defaults
agentcore launch # capture ARN and ID (might be needed from console)
cd ..

```

3. Package the lambda:

```bash
python ./bin/package_for_lambda.py
```

4. Bootstrap your AWS environment (if not already done):

```bash
npx cdk bootstrap
```

5. Deploy:


```bash
npx cdk deploy
```

6. To get notified of processing results, subscribe to the `agent-notifications` SNS topic. In the SNS console, select the `agent-notifications` topic, click "Create subscription", select `Email` for the Protocol, enter your email address for the Endpoint, and click "create subscription".

## Usage

After deployment, the Lambda function will automatically process any files uploaded to the `input/` folder in the created S3 bucket. The name of the S3 bucket is the value for `DocumentBucketName` in the output of the AgentLambdaStack CloudFormation template generated from the CDK deployment.

## Staging Data / Testing

There are helper scripts in the `sampledata` directory to empty/load HealthLake as necessary. The load script is for `sample1_cms-1500-P.pdf`. The value for `<data_store_id>` can be found in the CloudFormation stack for the HealthLakeDatastore resource or within the HealthLake console.

```bash
cd sampledata
python empty_healthlake.py <data_store_id> # if necessary

# Load up references, with a discrepancy in insured ID to simulate overcoming a failure
python load_sampledata.py <data_store_id> bda_output_insuredid_error.json

# Now push the test pdf to s3 and await SNS notification

```

## Cleanup

To remove all resources created by this example:

```bash
cd agentcore; bash cleanup_resources.sh
npx cdk destroy

```

## Security Best Practices

This project implements several security controls across its infrastructure and application layers:

- **Least-privilege IAM policies** — The Lambda function's IAM role is scoped to only the specific resources it needs (the document S3 bucket, SNS topics, HealthLake datastore, BDA project, and AgentCore runtime). No wildcard resource ARNs are used except for CloudWatch Logs.
- **S3 bucket hardening** — The document bucket enforces `BlockPublicAccess.BLOCK_ALL` to prevent any public access, and enables versioning for object-level auditability and recovery.
- **Encryption at rest** — S3 uses S3-managed encryption (SSE-S3), HealthLake uses an AWS-owned KMS key, and the SQS dead letter queue uses SQS-managed encryption.
- **No hardcoded secrets** — All configuration (bucket names, ARNs, datastore IDs) is passed via environment variables set by CDK at deploy time. No credentials or secrets are stored in code.
- **Dead letter queue for failed invocations** — A dedicated SQS DLQ with a 14-day retention captures Lambda failures to prevent silent data loss and enable investigation.
- **Error notification pipeline** — A separate SNS error topic provides real-time alerting on processing failures independent of the main notification flow.

> **Note:** The S3 bucket uses `removalPolicy: DESTROY` and `autoDeleteObjects: true` for development convenience. For production deployments, change to `RemovalPolicy.RETAIN` and disable auto-deletion to prevent accidental data loss.

## Additional Resources

- [AWS CDK TypeScript Documentation](https://docs.aws.amazon.com/cdk/latest/guide/work-with-cdk-typescript.html)
- [AWS Lambda Documentation](https://docs.aws.amazon.com/lambda/latest/dg/welcome.html)
- [Amazon Bedrock Data Automation Documentation](https://docs.aws.amazon.com/bedrock/latest/userguide/data-automation.html)
- [S3 Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/NotificationHowTo.html)
