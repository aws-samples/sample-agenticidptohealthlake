#!/usr/bin/env node
import { App } from "aws-cdk-lib";
import { AgentLambdaStack } from "../lib/agent-lambda-stack";
import * as fs from 'fs';
import * as yaml from 'js-yaml';
import * as path from 'path';

const app = new App();

// Read agentcore YAML configuration
const yamlPath = path.join(__dirname, '../agentcore/.bedrock_agentcore.yaml');
const yamlContent = fs.readFileSync(yamlPath, 'utf8');
const config = yaml.load(yamlContent) as any;

const agentCoreArn = config.agents.claimsprocessor.bedrock_agentcore.agent_arn;
const existingRoleArn = config.agents.claimsprocessor.aws.execution_role;

// prettier-ignore
new AgentLambdaStack(app, "AgentLambdaStack", {
  /* If you don't specify 'env', this stack will be environment-agnostic.
   * Account/Region-dependent features and context lookups will not work,
   * but a single synthesized template can be deployed anywhere. */

  /* Uncomment the next line to specialize this stack for the AWS Account
   * and Region that are implied by the current CLI configuration. */
  env: { account: process.env.CDK_DEFAULT_ACCOUNT, region: process.env.CDK_DEFAULT_REGION },
  agentCoreArn: agentCoreArn,
  existingRoleArn: existingRoleArn
});
