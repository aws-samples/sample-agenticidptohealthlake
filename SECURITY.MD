# Security Policy

## Reporting Security Vulnerabilities

We take the security of this project seriously. If you discover a security vulnerability, please follow the responsible disclosure process outlined below.

### How to Report

**DO NOT** report security vulnerabilities through public GitHub issues.

Instead, please report security vulnerabilities through one of the following channels:

1. **AWS Vulnerability Reporting Program (VRP)**
   - Email: aws-security@amazon.com
   - Web Form: https://aws.amazon.com/security/vulnerability-reporting/
   - PGP Key: Available at https://aws.amazon.com/security/pgp/

2. **Include the following information** (if applicable):
   - Type of vulnerability (e.g., injection, authentication bypass, data exposure)
   - Full paths of source file(s) related to the vulnerability
   - Location of the affected source code (tag/branch/commit or direct URL)
   - Step-by-step instructions to reproduce the issue
   - Proof-of-concept or exploit code (if possible)
   - Impact of the issue, including how an attacker might exploit it

### Response Timeline

| Milestone | Timeline |
|-----------|----------|
| Initial acknowledgment | Within 5 business days |
| Vulnerability confirmation | Within 10 business days |
| Status updates | Every 30 days until resolution |

### Disclosure Policy

- We follow **Coordinated Vulnerability Disclosure (CVD)** principles
- Please do not publicly disclose the vulnerability until we have addressed it
- We will acknowledge your contribution in our security advisories (unless you prefer to remain anonymous)

## Security Best Practices

When using this solution:

1. **Never commit real patient data** - Always use synthetic test data
2. **Never commit AWS credentials** - Use IAM roles and environment variables
3. **Never commit secrets** - Use AWS Secrets Manager or Systems Manager Parameter Store
4. **Review IAM policies** - Ensure least-privilege access for all resources
5. **Keep dependencies updated** - Regularly update packages to patch vulnerabilities
6. **Enable branch protection** - Require reviews before merging to main branch

## In-Scope Security Concerns

We welcome reports about:

- **Code vulnerabilities**: Injection flaws, authentication/authorization issues, insecure deserialization
- **AWS service integration issues**: Misconfigured HealthLake, Bedrock, S3, Lambda, DynamoDB, SNS/SQS
- **Protected Health Information (PHI) exposure**: Logging sensitive data, insecure data transmission
- **Insufficient input validation**: Missing sanitization of user inputs or file uploads
- **Inadequate data sanitization**: Improper handling of FHIR resources or claim data
- **Infrastructure as Code (CDK) security gaps**: Overly permissive IAM policies, missing encryption

## Out of Scope

The following are generally **not** considered security vulnerabilities:

- Vulnerabilities in third-party dependencies (report directly to the maintainer)
- Denial of Service (DoS) attacks
- Social engineering attacks
- Physical security issues
- Theoretical vulnerabilities without proof-of-concept
- Issues in experimental or deprecated code paths

## HIPAA Notice

This is a **demonstration solution** using synthetic data. For production healthcare workloads handling Protected Health Information (PHI):

- Ensure all AWS services are configured for HIPAA compliance
- Sign Business Associate Agreements (BAA) with AWS
- Enable encryption at rest and in transit for all data stores
- Implement comprehensive audit logging and monitoring
- Follow the [AWS HIPAA Compliance Whitepaper](https://docs.aws.amazon.com/whitepapers/latest/architecting-hipaa-security-and-compliance-on-aws/welcome.html)