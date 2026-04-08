#!/bin/bash
set -e

# Second Brain AWS Deployment Script
# Prerequisites: AWS CLI configured, SAM CLI installed

cd "$(dirname "$0")"

echo "=== Second Brain AWS Deployment ==="
echo ""

# Check for SAM CLI
if ! command -v sam &> /dev/null; then
    echo "Error: AWS SAM CLI not installed"
    echo "Install: brew install aws-sam-cli (Mac) or pip install aws-sam-cli"
    exit 1
fi

# Check for AWS credentials
if ! aws sts get-caller-identity &> /dev/null; then
    echo "Error: AWS credentials not configured"
    echo "Run: aws configure"
    exit 1
fi

# Prompt for required values if not set
if [ -z "$SECONDBRAIN_PASSWORD" ]; then
    read -sp "Enter password for web UI: " SECONDBRAIN_PASSWORD
    echo ""
fi

if [ -z "$GITHUB_OWNER" ]; then
    read -p "Enter GitHub owner (username/org): " GITHUB_OWNER
fi

if [ -z "$GITHUB_REPO" ]; then
    GITHUB_REPO="secondbrain-data"
fi

if [ -z "$GITHUB_TOKEN" ]; then
    read -sp "Enter GitHub token (leave empty for public repo): " GITHUB_TOKEN
    echo ""
fi

# Build
echo "Building Lambda package..."
sam build --template-file template.yaml

# Deploy
echo "Deploying to AWS..."
sam deploy \
    --template-file .aws-sam/build/template.yaml \
    --stack-name secondbrain \
    --capabilities CAPABILITY_IAM \
    --parameter-overrides \
        "WebPassword=$SECONDBRAIN_PASSWORD" \
        "GitHubOwner=$GITHUB_OWNER" \
        "GitHubRepo=$GITHUB_REPO" \
        "GitHubToken=$GITHUB_TOKEN" \
    --resolve-s3

echo ""
echo "=== Deployment Complete ==="
echo ""
echo "Get your API URL:"
echo "  aws cloudformation describe-stacks --stack-name secondbrain --query 'Stacks[0].Outputs[?OutputKey==\`ApiUrl\`].OutputValue' --output text"
echo ""
echo "To delete:"
echo "  sam delete --stack-name secondbrain"
