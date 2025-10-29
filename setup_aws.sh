#!/bin/bash
set -e

echo "=========================================="
echo "AWS Infrastructure Setup"
echo "=========================================="
echo ""

source .env

# Validate required variables
if [ -z "$AWS_REGION" ] || [ -z "$PROJECT_NAME" ] || [ -z "$REDSHIFT_MASTER_USERNAME" ] || [ -z "$REDSHIFT_MASTER_PASSWORD" ]; then
    echo "ERROR: Missing required environment variables in .env"
    exit 1
fi

# Get AWS Account ID
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
echo "AWS Account ID: $AWS_ACCOUNT_ID"

S3_BUCKET_NAME="${PROJECT_NAME}-data-${AWS_ACCOUNT_ID}"
REDSHIFT_CLUSTER_ID="${PROJECT_NAME}-cluster"
REDSHIFT_DB_NAME="medspa"

echo ""
echo "Configuration:"
echo "  Region: $AWS_REGION"
echo "  S3 Bucket: $S3_BUCKET_NAME"
echo "  Redshift Cluster: $REDSHIFT_CLUSTER_ID"
echo ""
read -p "Continue? (yes/no): " confirm
if [ "$confirm" != "yes" ]; then
    exit 0
fi

# Create S3 bucket
echo ""
echo "Creating S3 bucket..."
if ! aws s3 ls "s3://${S3_BUCKET_NAME}" 2>&1 | grep -q 'NoSuchBucket'; then
    echo "✓ Bucket already exists"
else
    aws s3 mb "s3://${S3_BUCKET_NAME}" --region "$AWS_REGION"
    aws s3api put-bucket-versioning \
        --bucket "$S3_BUCKET_NAME" \
        --versioning-configuration Status=Enabled
    echo "✓ Bucket created"
fi

# Create IAM role for Redshift
echo ""
echo "Creating IAM role..."
REDSHIFT_ROLE_NAME="${PROJECT_NAME}-redshift-role"

cat > /tmp/redshift-trust-policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {"Service": "redshift.amazonaws.com"},
    "Action": "sts:AssumeRole"
  }]
}
EOF

if aws iam get-role --role-name "$REDSHIFT_ROLE_NAME" 2>&1 | grep -q 'NoSuchEntity'; then
    aws iam create-role \
        --role-name "$REDSHIFT_ROLE_NAME" \
        --assume-role-policy-document file:///tmp/redshift-trust-policy.json
    aws iam attach-role-policy \
        --role-name "$REDSHIFT_ROLE_NAME" \
        --policy-arn "arn:aws:iam::aws:policy/AmazonS3ReadOnlyAccess"
    echo "✓ Role created"
else
    echo "✓ Role already exists"
fi

REDSHIFT_ROLE_ARN=$(aws iam get-role --role-name "$REDSHIFT_ROLE_NAME" --query 'Role.Arn' --output text)

# Create security group
echo ""
echo "Creating security group..."
SECURITY_GROUP_NAME="${PROJECT_NAME}-sg"
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=isDefault,Values=true" --query 'Vpcs[0].VpcId' --output text)

SECURITY_GROUP_ID=$(aws ec2 describe-security-groups \
    --filters "Name=group-name,Values=$SECURITY_GROUP_NAME" "Name=vpc-id,Values=$VPC_ID" \
    --query 'SecurityGroups[0].GroupId' --output text 2>/dev/null || echo "None")

if [ "$SECURITY_GROUP_ID" == "None" ]; then
    SECURITY_GROUP_ID=$(aws ec2 create-security-group \
        --group-name "$SECURITY_GROUP_NAME" \
        --description "Medspa Analytics" \
        --vpc-id "$VPC_ID" \
        --query 'GroupId' --output text)
    
    MY_IP=$(curl -s https://checkip.amazonaws.com)
    
    aws ec2 authorize-security-group-ingress --group-id "$SECURITY_GROUP_ID" --protocol tcp --port 5439 --cidr 0.0.0.0/0
    aws ec2 authorize-security-group-ingress --group-id "$SECURITY_GROUP_ID" --protocol tcp --port 4000 --cidr 0.0.0.0/0
    aws ec2 authorize-security-group-ingress --group-id "$SECURITY_GROUP_ID" --protocol tcp --port 8501 --cidr 0.0.0.0/0
    aws ec2 authorize-security-group-ingress --group-id "$SECURITY_GROUP_ID" --protocol tcp --port 22 --cidr "${MY_IP}/32"
    
    echo "✓ Security group created"
else
    echo "✓ Security group already exists"
fi

# Create Redshift cluster
echo ""
echo "Creating Redshift cluster (5-10 minutes)..."
CLUSTER_STATUS=$(aws redshift describe-clusters \
    --cluster-identifier "$REDSHIFT_CLUSTER_ID" \
    --query 'Clusters[0].ClusterStatus' --output text 2>/dev/null || echo "None")

if [ "$CLUSTER_STATUS" == "None" ]; then
    aws redshift create-cluster \
        --cluster-identifier "$REDSHIFT_CLUSTER_ID" \
        --cluster-type single-node \
        --node-type dc2.large \
        --master-username "$REDSHIFT_MASTER_USERNAME" \
        --master-user-password "$REDSHIFT_MASTER_PASSWORD" \
        --db-name "$REDSHIFT_DB_NAME" \
        --vpc-security-group-ids "$SECURITY_GROUP_ID" \
        --iam-roles "$REDSHIFT_ROLE_ARN" \
        --publicly-accessible \
        --region "$AWS_REGION"
    
    aws redshift wait cluster-available --cluster-identifier "$REDSHIFT_CLUSTER_ID"
    echo "✓ Cluster created"
elif [ "$CLUSTER_STATUS" == "available" ]; then
    echo "✓ Cluster already available"
else
    aws redshift wait cluster-available --cluster-identifier "$REDSHIFT_CLUSTER_ID"
fi

REDSHIFT_ENDPOINT=$(aws redshift describe-clusters \
    --cluster-identifier "$REDSHIFT_CLUSTER_ID" \
    --query 'Clusters[0].Endpoint.Address' --output text)

REDSHIFT_PORT=$(aws redshift describe-clusters \
    --cluster-identifier "$REDSHIFT_CLUSTER_ID" \
    --query 'Clusters[0].Endpoint.Port' --output text)

# Update .env file
echo "" >> .env
echo "# Auto-generated from setup_aws.sh" >> .env
echo "REDSHIFT_HOST=$REDSHIFT_ENDPOINT" >> .env
echo "REDSHIFT_PORT=$REDSHIFT_PORT" >> .env
echo "REDSHIFT_DATABASE=$REDSHIFT_DB_NAME" >> .env
echo "S3_BUCKET=$S3_BUCKET_NAME" >> .env
echo "REDSHIFT_ROLE_ARN=$REDSHIFT_ROLE_ARN" >> .env

echo ""
echo "=========================================="
echo "Infrastructure Complete!"
echo "=========================================="
echo ""
echo "Redshift Endpoint: $REDSHIFT_ENDPOINT:$REDSHIFT_PORT"
echo "Database: $REDSHIFT_DB_NAME"
echo "S3 Bucket: $S3_BUCKET_NAME"