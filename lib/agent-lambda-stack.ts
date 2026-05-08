import { Duration, Stack, StackProps, SymlinkFollowMode, RemovalPolicy, CfnOutput } from "aws-cdk-lib";
import { Construct } from "constructs";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as iam from "aws-cdk-lib/aws-iam";
import * as s3 from "aws-cdk-lib/aws-s3";
import * as s3n from "aws-cdk-lib/aws-s3-notifications";
import * as sns from "aws-cdk-lib/aws-sns";
import * as sqs from "aws-cdk-lib/aws-sqs";
import * as healthlake from "aws-cdk-lib/aws-healthlake";
import * as bedrock from "aws-cdk-lib/aws-bedrock"
import * as path from "path";
import * as fs from "fs";

interface AgentLambdaStackProps extends StackProps {
  existingRoleArn: string;
  agentCoreArn: string;
}

export class AgentLambdaStack extends Stack {
  constructor(scope: Construct, id: string, props: AgentLambdaStackProps) {
    super(scope, id, props);

    const packagingDirectory = path.join(__dirname, "../packaging");
    const zipDependencies = path.join(packagingDirectory, "dependencies.zip");
    const zipApp = path.join(packagingDirectory, "app.zip");

    // Create S3 bucket for document storage and processing
    // ⚠️ WARNING: Development/Demo Settings
    // For production use:
    // - Change removalPolicy to RemovalPolicy.RETAIN
    // - Remove autoDeleteObjects or set to false
    // - Consider adding lifecycle policies for data retention
    const documentBucket = new s3.Bucket(this, "DocumentBucket", {
      bucketName: `agent-documents-${this.account}-${this.region}`,
      versioned: true,
      encryption: s3.BucketEncryption.S3_MANAGED,
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      removalPolicy: RemovalPolicy.DESTROY, // For development - change to RETAIN for production
      autoDeleteObjects: true, // For development - remove for production
    });

    // Create SNS topic for notifications
    const notificationTopic = new sns.Topic(this, "NotificationTopic", {
      topicName: "agent-notifications",
      displayName: "Agent Processing Notifications",
    });

    // Create Dead Letter Queue for Lambda failures
    const deadLetterQueue = new sqs.Queue(this, "DeadLetterQueue", {
      queueName: "agent-lambda-dlq",
      retentionPeriod: Duration.days(14),
      encryption: sqs.QueueEncryption.SQS_MANAGED,
    });

    // Create SNS topic for error notifications
    const errorTopic = new sns.Topic(this, "ErrorTopic", {
      topicName: "agent-errors",
      displayName: "Agent Error Notifications",
    });

    // Create HealthLake datastore (without synthetic data)
    const healthlakeDatastore = new healthlake.CfnFHIRDatastore(this, "HealthLakeDatastore", {
      datastoreName: "agent-healthlake-datastore",
      datastoreTypeVersion: "R4",
      // No preloadDataConfig - this creates an empty datastore
      sseConfiguration: {
        kmsEncryptionConfig: {
          cmkType: "AWS_OWNED_KMS_KEY",
        },
      },
    });

    //Bedrock Data Automation Blueprint
    const bdaBlueprint1 = new bedrock.CfnBlueprint(this, "bdaclaimblueprint1", {
      type: "DOCUMENT",
      blueprintName: "AgenticHealthcareIDP",
      schema: JSON.parse(fs.readFileSync('./BDA_blueprints/blueprintcms1500.json', 'utf-8'))
    });

    //Bedrock Data Automation Project
    const bdaProject = new bedrock.CfnDataAutomationProject(this, "bdaProject", {
      projectDescription: "BDA for processing healthcare claims",
      projectName: "AgenticHealthcareIDP",
      customOutputConfiguration: {
        blueprints: [
          {
            blueprintArn: bdaBlueprint1.attrBlueprintArn
          }
        ]
      },
      standardOutputConfiguration: {
        document: {
          extraction: {
            granularity: {
              types: [
                // "DOCUMENT",
                "PAGE",
                "ELEMENT",
                // "WORD",
                // "LINE"
              ]
            },
            boundingBox: {
              state: "ENABLED"
            }
          },
          generativeField: {
            state: "ENABLED"
          },
          outputFormat: {
            textFormat: {
              types: [
                // "PLAIN_TEXT",
                "MARKDOWN",
                // "HTML",
                // "CSV"
              ]
            },
            additionalFileFormat: {
              state: "ENABLED"
            }
          }
        },
        image: {
          extraction: {
            category: {
              state: "ENABLED",
              types: [
                // "CONTENT_MODERATION",
                "TEXT_DETECTION",
                // "LOGOS"
              ]
            },
            boundingBox: {
              state: "ENABLED"
            }
          },
          generativeField: {
            state: "ENABLED",
            types: [
              "IMAGE_SUMMARY",
              // "IAB"
            ]
          }
        },
        video: {
          extraction: {
            category: {
              state: "ENABLED",
              types: [
                // "CONTENT_MODERATION",
                "TEXT_DETECTION",
                // "TRANSCRIPT",
                // "LOGOS"
              ]
            },
            boundingBox: {
              state: "ENABLED"
            }
          },
          generativeField: {
            state: "ENABLED",
            types: [
              "VIDEO_SUMMARY",
              // "IAB",
              "CHAPTER_SUMMARY"
            ]
          }
        },
        audio: {
          extraction: {
            category: {
              state: "ENABLED",
              types: [
                // "AUDIO_CONTENT_MODERATION",
                "TRANSCRIPT",
                // "TOPIC_CONTENT_MODERATION"
              ]
            }
          },
          generativeField: {
            state: "ENABLED",
            types: [
              "AUDIO_SUMMARY",
              // "IAB",
              // "TOPIC_SUMMARY"
            ]
          }
        }
      }
    });

    // // Create a lambda layer with dependencies
    const dependenciesLayer = new lambda.LayerVersion(this, "DependenciesLayer", {
      code: lambda.Code.fromAsset(zipDependencies),
      compatibleRuntimes: [lambda.Runtime.PYTHON_3_12],
      description: "Dependencies needed for agent-based lambda",
    });

    // Add HealthLake permissions to existing external role if provided
    if (props.existingRoleArn) {
      const existingRole = iam.Role.fromRoleArn(this, "ExistingExternalRole", props.existingRoleArn);
      existingRole.attachInlinePolicy(new iam.Policy(this, 'HealthLakePolicy', {
        statements: [
          new iam.PolicyStatement({
            actions: [
              "healthlake:CreateResource",
              "healthlake:ReadResource", 
              "healthlake:UpdateResource",
              "healthlake:DeleteResource",
              "healthlake:SearchWithGet",
              "healthlake:SearchWithPost",
              "healthlake:GetCapabilities",
              "healthlake:DescribeFHIRDatastore",
              "healthlake:ListFHIRDatastores"
            ],
            resources: [
              healthlakeDatastore.attrDatastoreArn,
              `${healthlakeDatastore.attrDatastoreArn}/*`
            ]
          })
        ]
      }));
    }

    // Define the Lambda function
    const agentFunction = new lambda.Function(this, "AgentLambda", {
      runtime: lambda.Runtime.PYTHON_3_12,
      functionName: "AgentFunction", 
      description: "A function that processes documents with Bedrock Data Automation and manages FHIR resources",
      handler: "agent_handler.handler",
      code: lambda.Code.fromAsset(zipApp),
      timeout: Duration.minutes(15),
      memorySize: 1024,
      layers: [dependenciesLayer],
      architecture: lambda.Architecture.ARM_64,
      deadLetterQueue: deadLetterQueue,
      retryAttempts: 2,

      environment: {
        DOCUMENT_BUCKET_NAME: documentBucket.bucketName,
        SNS_TOPIC_ARN: notificationTopic.topicArn,
        ERROR_TOPIC_ARN: errorTopic.topicArn,
        HEALTHLAKE_DATASTORE_ID: healthlakeDatastore.attrDatastoreId,
        BDA_PROJECT_ARN: bdaProject.attrProjectArn,
        BDA_AUTOMATION_PROFILE_ARN: `arn:aws:bedrock:${this.region}:${this.account}:data-automation-profile/us.data-automation-v1`,
        AGENTCORE_ARN: props.agentCoreArn
      }
    });

    // Add S3 event notification to trigger Lambda when new files are uploaded
    documentBucket.addEventNotification(
      s3.EventType.OBJECT_CREATED,
      new s3n.LambdaDestination(agentFunction),
      {
        prefix: "input/",
        suffix: ".pdf" // Only trigger for files inside input/, not the folder itself
      }
    );

    // Add comprehensive permissions for the Lambda function
    
    // Bedrock permissions
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "bedrock-agentcore:InvokeAgentRuntime"
        ],
        resources: [`arn:aws:bedrock-agentcore:${this.region}:${this.account}:runtime/claimsprocessor-*`],
      }),
    );

    // Bedrock Data Automation permissions
    // Note that cross-region inference can occur
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "bedrock:InvokeDataAutomationAsync",
          "bedrock:GetDataAutomationProject",
          "bedrock:GetDataAutomationStatus"
        ],
        resources: [
          bdaProject.attrProjectArn,
          `arn:aws:bedrock:*:${this.account}:data-automation-profile/*.data-automation-v1`,
          `arn:aws:bedrock:*:${this.account}:data-automation-invocation/*`
        ],
      }),
    );

    // SQS permissions for DLQ
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: ["sqs:SendMessage", "sqs:GetQueueAttributes"],
        resources: [deadLetterQueue.queueArn],
      }),
    );

    // S3 permissions
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket",
          "s3:GetObjectVersion",
          "s3:PutObjectAcl"
        ],
        resources: [
          documentBucket.bucketArn,
          `${documentBucket.bucketArn}/*`
        ],
      }),
    );

    // SNS permissions
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "sns:Publish",
          "sns:GetTopicAttributes",
          "sns:ListTopics"
        ],
      resources: [notificationTopic.topicArn, errorTopic.topicArn],
      }),
    );

    // CloudWatch Logs permissions
    agentFunction.addToRolePolicy(
      new iam.PolicyStatement({
        actions: [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        resources: [`arn:aws:logs:${this.region}:${this.account}:*`],
      }),
    );

    // Output important resource information
    // CloudFormation Outputs for monitoring
    new CfnOutput(this, "DeadLetterQueueUrl", {
      value: deadLetterQueue.queueUrl,
      description: "Dead Letter Queue URL for monitoring failed Lambda executions"
    });

    new CfnOutput(this, "ErrorTopicArn", {
      value: errorTopic.topicArn,
      description: "SNS Topic ARN for Lambda error notifications"
    });

    new CfnOutput(this, "LambdaFunctionName", {
      value: agentFunction.functionName,
      description: "Lambda function name for CloudWatch monitoring"
    });

    new CfnOutput(this, "DocumentBucketName", {
      value: documentBucket.bucketName,
      description: "S3 bucket for document storage",
    });

    new CfnOutput(this, "SNSTopicArn", {
      value: notificationTopic.topicArn,
      description: "SNS topic for notifications",
    });

    new CfnOutput(this, "HealthLakeDatastoreId", {
      value: healthlakeDatastore.attrDatastoreId,
      description: "HealthLake datastore ID",
    });

    new CfnOutput(this, "HealthLakeDatastoreArn", {
      value: healthlakeDatastore.attrDatastoreArn,
      description: "HealthLake datastore ARN",
    });

    new CfnOutput(this, "BDAProjectArn", {
      value: bdaProject.attrProjectArn,
      description: "Bedrock Data Automation project ARN",
    });

    new CfnOutput(this, "BDABlueprintArn", {
      value: bdaBlueprint1.attrBlueprintArn,
      description: "Bedrock Data Automation blueprint ARN",
    });
  }
}
