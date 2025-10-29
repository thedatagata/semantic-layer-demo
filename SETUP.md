# Medspa Analytics - Complete Setup Guide

Self-service BI platform for medspa businesses. Natural language queries powered by Claude.

---

## Prerequisites

- AWS account with admin access
- Python 3.11+
- Anthropic API key from [console.anthropic.com](https://console.anthropic.com)
- Basic familiarity with terminal/command line

---

## Quick Setup

### 1. Environment Configuration

Create `.env` file:

```bash
# AWS Configuration
AWS_REGION=us-east-1
PROJECT_NAME=medspa-analytics

# Redshift Credentials
REDSHIFT_MASTER_USERNAME=admin
REDSHIFT_MASTER_PASSWORD=YourSecurePassword123!

# Anthropic API Key
ANTHROPIC_API_KEY=sk-ant-...

# Auto-populated by setup scripts (leave blank)
REDSHIFT_HOST=
REDSHIFT_PORT=5439
REDSHIFT_DATABASE=medspa
S3_BUCKET=
REDSHIFT_ROLE_ARN=

# Cube API URL
CUBE_API_URL=http://localhost:4000
```

### 2. Install Dependencies

Create `requirements.txt`:

```txt
python-dotenv>=1.0.0
dlt[postgres]>=0.4.0
psycopg2-binary>=2.9.9
langchain-anthropic>=0.1.0
langchain-community>=0.0.38
langchain-core>=0.1.0
langchain-huggingface>=0.0.1
chromadb>=0.4.22
sentence-transformers>=2.2.2
streamlit>=1.30.0
plotly>=5.18.0
pandas>=2.1.4
requests>=2.31.0
boto3>=1.34.0
```

### 3. Run Complete Setup

```bash
chmod +x setup.sh
./setup.sh
```

---

## Installation Scripts

### setup.sh - Main Setup Script

```bash
#!/bin/bash
set -e

echo "Medspa Analytics - Automated Setup"
echo "===================================="
echo ""

# Check .env exists
if [ ! -f .env ]; then
    echo "ERROR: .env file not found. Run: cp .env.example .env"
    exit 1
fi

source .env

# Validate required env vars
if [ -z "$REDSHIFT_MASTER_PASSWORD" ] || [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "ERROR: Set REDSHIFT_MASTER_PASSWORD and ANTHROPIC_API_KEY in .env"
    exit 1
fi

# Install uv
echo "1/7 Installing uv..."
if ! command -v uv &> /dev/null; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.cargo/bin:$PATH"
fi

# Install AWS CLI
echo "2/7 Installing AWS CLI..."
if ! command -v aws &> /dev/null; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
        brew install awscli
    else
        curl "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o "awscliv2.zip"
        unzip -q awscliv2.zip
        sudo ./aws/install
        rm -rf aws awscliv2.zip
    fi
fi

# Configure AWS CLI
echo "Configuring AWS CLI..."
aws configure

# Install Node.js
echo "3/7 Installing Node.js..."
if ! command -v node &> /dev/null; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
        brew install node
    else
        curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
        sudo apt-get install -y nodejs
    fi
fi

# Install Python dependencies
echo "4/7 Installing Python dependencies..."
uv venv
source .venv/bin/activate
uv pip install -r requirements.txt

# Deploy AWS infrastructure
echo "5/7 Deploying AWS infrastructure (10-15 min)..."
chmod +x setup_aws.sh
./setup_aws.sh

# Reload env with AWS outputs
source .env

# Generate mock data
echo "6/7 Generating mock data..."
python generate_data.py

# Setup Cube
echo "7/7 Setting up Cube..."
chmod +x setup_cube.sh
./setup_cube.sh

echo ""
echo "Setup complete! Run: ./start.sh"
```

### setup_aws.sh - AWS Infrastructure

```bash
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
```

### setup_cube.sh - Cube Configuration

```bash
#!/bin/bash
set -e

echo "=========================================="
echo "Cube Setup"
echo "=========================================="
echo ""

source .env

if [ -z "$REDSHIFT_HOST" ]; then
    echo "ERROR: REDSHIFT_HOST not set. Run setup_aws.sh first."
    exit 1
fi

# Install Cube CLI
echo "Installing Cube CLI..."
if ! command -v cube &> /dev/null; then
    npm install -g cubejs-cli
fi

# Create Cube project
echo "Creating Cube project..."
CUBE_PROJECT_DIR="cube-project"

if [ ! -d "$CUBE_PROJECT_DIR" ]; then
    npx cubejs-cli create "$CUBE_PROJECT_DIR" -d postgres
fi

cd "$CUBE_PROJECT_DIR"
npm install

# Configure Cube
cat > cube.js <<EOF
module.exports = {
  checkAuth: (req, auth) => {},
  queryRewrite: (query, { securityContext }) => query,
  contextToAppId: ({ securityContext }) => 'CUBEJS_APP',
  scheduledRefreshTimer: 60,
};
EOF

cat > .env <<EOF
CUBEJS_DB_TYPE=postgres
CUBEJS_DB_HOST=${REDSHIFT_HOST}
CUBEJS_DB_PORT=${REDSHIFT_PORT:-5439}
CUBEJS_DB_NAME=${REDSHIFT_DATABASE}
CUBEJS_DB_USER=${REDSHIFT_MASTER_USERNAME}
CUBEJS_DB_PASS=${REDSHIFT_MASTER_PASSWORD}
CUBEJS_DB_SSL=true
CUBEJS_DEV_MODE=true
CUBEJS_API_SECRET=mysupersecret
CUBEJS_WEB_SOCKETS=true
CUBEJS_EXTERNAL_DEFAULT=false
CUBEJS_SCHEDULED_REFRESH_DEFAULT=false
EOF

# Copy model files
mkdir -p model
for file in ../appointments.yml ../services.yml ../providers.yml ../locations.yml ../campaigns.yml ../patients.yml ../period_over_period.yml; do
    if [ -f "$file" ]; then
        cp "$file" model/
    fi
done

cd ..
echo "✓ Cube configured"
```

### generate_data.py - Mock Data Pipeline

```python
"""
Medspa Analytics - Mock Data Generator
Generates realistic synthetic data and loads to Redshift via dlt
"""

import os
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any
import dlt
from dotenv import load_dotenv

load_dotenv()

# Configuration
NUM_LOCATIONS = 5
NUM_PROVIDERS = 20
NUM_SERVICES = 30
NUM_CAMPAIGNS = 12
NUM_PATIENTS = 500
NUM_APPOINTMENTS = 10000
START_DATE = datetime.now() - timedelta(days=730)
END_DATE = datetime.now()


def generate_locations() -> List[Dict[str, Any]]:
    """Generate medspa location data"""
    cities = [
        ("Los Angeles", "CA"),
        ("Miami", "FL"),
        ("New York", "NY"),
        ("Dallas", "TX"),
        ("Chicago", "IL"),
    ]
    
    locations = []
    for i, (city, state) in enumerate(cities[:NUM_LOCATIONS], 1):
        opened_date = START_DATE - timedelta(days=random.randint(365, 1825))
        locations.append({
            "location_id": i,
            "location_name": f"{city} MedSpa",
            "city": city,
            "state": state,
            "opened_date": opened_date.date(),
        })
    
    return locations


def generate_providers() -> List[Dict[str, Any]]:
    """Generate healthcare provider data"""
    first_names = ["Sarah", "Michael", "Jennifer", "David", "Lisa", "James", "Emily", "Robert", "Amanda", "Christopher"]
    last_names = ["Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez", "Hernandez"]
    
    roles = ["Physician", "Nurse Practitioner", "Physician Assistant", "Registered Nurse", "Medical Aesthetician"]
    
    specialties_by_role = {
        "Physician": ["Dermatology, Cosmetic Surgery", "Dermatology, Laser Treatments", "Plastic Surgery, Injectables"],
        "Nurse Practitioner": ["Injectables, Skincare", "Laser Treatments, Body Contouring", "Injectables, Dermal Fillers"],
        "Physician Assistant": ["Injectables, Skincare", "Laser Treatments", "Body Contouring, Wellness"],
        "Registered Nurse": ["Laser Treatments, Skincare", "Body Contouring", "IV Therapy, Wellness"],
        "Medical Aesthetician": ["Facials, Chemical Peels", "Skincare, Microneedling", "Laser Hair Removal"],
    }
    
    providers = []
    for i in range(1, NUM_PROVIDERS + 1):
        role = random.choice(roles)
        name = f"{random.choice(first_names)} {random.choice(last_names)}"
        specialties = random.choice(specialties_by_role[role])
        
        providers.append({
            "provider_id": i,
            "provider_name": name,
            "role": role,
            "specialties": specialties,
        })
    
    return providers


def generate_services() -> List[Dict[str, Any]]:
    """Generate service catalog"""
    services_data = [
        ("Botox - Forehead", "Injectables", 350, 30),
        ("Botox - Crow's Feet", "Injectables", 300, 30),
        ("Botox - Full Face", "Injectables", 750, 45),
        ("Juvederm - Lips", "Injectables", 650, 30),
        ("Restylane - Cheeks", "Injectables", 800, 45),
        ("Sculptra - Face", "Injectables", 1200, 60),
        ("Laser Hair Removal - Small Area", "Laser Treatments", 150, 30),
        ("Laser Hair Removal - Large Area", "Laser Treatments", 350, 60),
        ("IPL Photofacial", "Laser Treatments", 400, 45),
        ("Laser Skin Resurfacing", "Laser Treatments", 800, 90),
        ("Laser Tattoo Removal", "Laser Treatments", 300, 30),
        ("HydraFacial", "Skincare", 200, 60),
        ("Chemical Peel - Light", "Skincare", 150, 45),
        ("Chemical Peel - Medium", "Skincare", 300, 60),
        ("Microneedling", "Skincare", 350, 60),
        ("Dermaplaning", "Skincare", 125, 30),
        ("Custom Facial", "Skincare", 175, 60),
        ("CoolSculpting - Small Area", "Body Contouring", 750, 60),
        ("CoolSculpting - Large Area", "Body Contouring", 1200, 90),
        ("Emsculpt", "Body Contouring", 900, 45),
        ("Cellfina Cellulite Treatment", "Body Contouring", 3500, 120),
        ("Radiofrequency Body Contouring", "Body Contouring", 600, 60),
        ("IV Vitamin Therapy - Hydration", "Wellness", 150, 45),
        ("IV Vitamin Therapy - Immunity", "Wellness", 200, 45),
        ("IV Vitamin Therapy - Energy", "Wellness", 225, 45),
        ("Vitamin B12 Injection", "Wellness", 35, 15),
        ("Weight Loss Consultation", "Wellness", 100, 30),
        ("Hormone Therapy Consultation", "Wellness", 200, 45),
    ]
    
    services = []
    for i, (name, category, price, duration) in enumerate(services_data[:NUM_SERVICES], 1):
        services.append({
            "service_id": i,
            "service_name": name,
            "category": category,
            "base_price": price,
            "duration_minutes": duration,
        })
    
    return services


def generate_campaigns() -> List[Dict[str, Any]]:
    """Generate marketing campaign data"""
    campaigns_data = [
        ("Spring Refresh - Botox Special", "Paid Social", 15000),
        ("Summer Body Ready - CoolSculpting", "Paid Search", 25000),
        ("Fall Facial Series", "Email", 5000),
        ("Holiday Glam Package", "Paid Social", 18000),
        ("New Year New You - Injectables", "Paid Search", 30000),
        ("Valentine's Day Couples Package", "Social", 3000),
        ("Referral Rewards Program", "Referral", 10000),
        ("Local Magazine Feature", "Promotion", 8000),
        ("Instagram Influencer Partnership", "Paid Social", 12000),
        ("Google Ads - Laser Hair Removal", "Paid Search", 20000),
        ("Email Newsletter - Monthly", "Email", 2000),
        ("Facebook Retargeting Campaign", "Paid Social", 15000),
    ]
    
    campaigns = []
    current_date = START_DATE
    
    for i, (name, channel, budget) in enumerate(campaigns_data[:NUM_CAMPAIGNS], 1):
        start_date = current_date + timedelta(days=random.randint(0, 60))
        end_date = start_date + timedelta(days=random.randint(30, 90))
        
        campaigns.append({
            "campaign_id": i,
            "campaign_name": name,
            "channel": channel,
            "start_date": start_date.date(),
            "end_date": end_date.date(),
            "budget": budget,
        })
        
        current_date += timedelta(days=30)
    
    return campaigns


def generate_patients(campaigns: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Generate patient data"""
    first_names_f = ["Emma", "Olivia", "Sophia", "Isabella", "Mia", "Charlotte", "Amelia", "Harper", "Evelyn", "Abigail"]
    first_names_m = ["Liam", "Noah", "William", "James", "Oliver", "Benjamin", "Elijah", "Lucas", "Mason", "Logan"]
    last_names = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez"]
    
    referral_sources = [
        "Google Search", "Yelp", "Instagram", "Facebook", "TikTok",
        "Referral - Friend", "Referral - Family", "Email Campaign",
        "Billboard", "Radio"
    ]
    
    zip_codes = ["90210", "33139", "10001", "75201", "60611"]
    
    patients = []
    for i in range(1, NUM_PATIENTS + 1):
        gender = random.choice(["Female", "Male"])
        first_name = random.choice(first_names_f if gender == "Female" else first_names_m)
        age = int(random.triangular(21, 75, 38))
        dob = datetime.now() - timedelta(days=age * 365 + random.randint(0, 365))
        first_visit = START_DATE + timedelta(days=random.randint(0, 600))
        
        patients.append({
            "patient_id": i,
            "first_name": first_name,
            "last_name": random.choice(last_names),
            "date_of_birth": dob.date(),
            "gender": gender,
            "zip_code": random.choice(zip_codes),
            "first_visit_date": first_visit.date(),
            "referral_source": random.choice(referral_sources),
        })
    
    return patients


def generate_appointments(
    patients: List[Dict[str, Any]],
    providers: List[Dict[str, Any]],
    locations: List[Dict[str, Any]],
    services: List[Dict[str, Any]],
    campaigns: List[Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """Generate appointment data with realistic patterns"""
    appointments = []
    appointment_id = 1
    
    for _ in range(NUM_APPOINTMENTS):
        patient = random.choice(patients)
        patient_first_visit = datetime.strptime(str(patient["first_visit_date"]), "%Y-%m-%d")
        
        days_after_first = random.randint(0, (END_DATE - patient_first_visit).days)
        appointment_date = patient_first_visit + timedelta(days=days_after_first)
        
        if appointment_date > END_DATE:
            continue
        
        location = random.choice(locations)
        provider = random.choice(providers)
        service = random.choice(services)
        
        active_campaigns = [c for c in campaigns 
                          if datetime.strptime(str(c["start_date"]), "%Y-%m-%d") <= appointment_date <= 
                             datetime.strptime(str(c["end_date"]), "%Y-%m-%d")]
        campaign = random.choice(active_campaigns) if active_campaigns else None
        
        status_roll = random.random()
        if status_roll < 0.85:
            status = "Completed"
        elif status_roll < 0.95:
            status = "No-Show"
        else:
            status = "Cancelled"
        
        if status == "Completed":
            units = random.choices([1, 2, 3], weights=[0.7, 0.2, 0.1])[0]
            discount = random.uniform(10, 20) if random.random() < 0.2 else 0
            base_revenue = service["base_price"] * units
            revenue = base_revenue * (1 - discount / 100)
        else:
            units = 0
            discount = 0
            revenue = 0
        
        appointments.append({
            "appointment_id": appointment_id,
            "patient_id": patient["patient_id"],
            "provider_id": provider["provider_id"],
            "location_id": location["location_id"],
            "service_id": service["service_id"],
            "campaign_id": campaign["campaign_id"] if campaign else None,
            "appointment_date": appointment_date.date(),
            "status": status,
            "units_purchased": units,
            "discount_percent": round(discount, 2),
            "revenue": round(revenue, 2),
        })
        
        appointment_id += 1
    
    return appointments


@dlt.source
def medspa_data_source():
    """dlt source that generates all medspa data"""
    print("Generating locations...")
    locations = generate_locations()
    
    print("Generating providers...")
    providers = generate_providers()
    
    print("Generating services...")
    services = generate_services()
    
    print("Generating campaigns...")
    campaigns = generate_campaigns()
    
    print("Generating patients...")
    patients = generate_patients(campaigns)
    
    print("Generating appointments...")
    appointments = generate_appointments(patients, providers, locations, services, campaigns)
    
    print(f"\nGenerated {len(appointments)} appointments for {len(patients)} patients")
    
    return {
        "locations": dlt.resource(locations, name="locations", write_disposition="replace"),
        "providers": dlt.resource(providers, name="providers", write_disposition="replace"),
        "services": dlt.resource(services, name="services", write_disposition="replace"),
        "campaigns": dlt.resource(campaigns, name="campaigns", write_disposition="replace"),
        "patients": dlt.resource(patients, name="patients", write_disposition="replace"),
        "appointments": dlt.resource(appointments, name="appointments", write_disposition="replace"),
    }


def main():
    """Main execution function"""
    print("=" * 50)
    print("Medspa Analytics - Data Generation")
    print("=" * 50)
    print()
    
    required_vars = ["REDSHIFT_HOST", "REDSHIFT_DATABASE", "REDSHIFT_MASTER_USERNAME", "REDSHIFT_MASTER_PASSWORD"]
    missing_vars = [var for var in required_vars if not os.getenv(var)]
    
    if missing_vars:
        print(f"ERROR: Missing environment variables: {', '.join(missing_vars)}")
        return
    
    pipeline = dlt.pipeline(
        pipeline_name="medspa_analytics",
        destination=dlt.destinations.postgres(
            credentials={
                "database": os.getenv("REDSHIFT_DATABASE"),
                "username": os.getenv("REDSHIFT_MASTER_USERNAME"),
                "password": os.getenv("REDSHIFT_MASTER_PASSWORD"),
                "host": os.getenv("REDSHIFT_HOST"),
                "port": int(os.getenv("REDSHIFT_PORT", 5439)),
            }
        ),
        dataset_name="medspa",
    )
    
    print("Loading data to Redshift...")
    source = medspa_data_source()
    
    for table_name, resource in source.items():
        print(f"Loading {table_name}...")
        load_info = pipeline.run(resource)
        print(f"  ✓ Loaded {table_name}")
    
    print("\n" + "=" * 50)
    print("Data Generation Complete!")
    print("=" * 50)


if __name__ == "__main__":
    main()
```

### start.sh - Service Launcher

```bash
#!/bin/bash

echo "Starting Medspa Analytics..."
echo ""

# Start Cube in background
echo "Starting Cube on http://localhost:4000"
cd cube-project && npm run dev > /dev/null 2>&1 &
CUBE_PID=$!
cd ..

# Wait for Cube to be ready
sleep 5

# Activate venv and start Streamlit
echo "Starting Streamlit on http://localhost:8501"
source .venv/bin/activate
streamlit run langchain_cube_streamlit.py

# Cleanup on exit
trap "kill $CUBE_PID" EXIT
```

---

## Usage

After setup completes:

```bash
./start.sh
```

Navigate to http://localhost:8501 and ask questions like:
- "What are my top revenue services?"
- "Which marketing campaigns have the best ROI?"
- "Show provider utilization by location"

---

## Troubleshooting

**Cube connection errors**: Check security group allows port 5439. Verify `.env` has correct `REDSHIFT_HOST`.

**Vector store errors**: Delete `chroma_db/` directory and restart Streamlit.

**Query timeouts**: Add date filters to questions or simplify queries.

**AWS CLI not configured**: Run `aws configure` and enter your credentials.

---

## Architecture

- **Redshift**: Data warehouse (dc2.large cluster)
- **Cube**: Semantic layer (YAML model definitions)
- **LangChain + Claude**: Natural language query translation
- **Streamlit**: User interface
- **ChromaDB**: Vector store for semantic search

## Cost

Approximately $200-300/month (primarily Redshift). Pause cluster when not in use to reduce costs.

## Project Structure

```
medspa-analytics/
├── .env                          # Configuration
├── requirements.txt              # Python dependencies
├── setup.sh                      # Main setup script
├── setup_aws.sh                  # AWS provisioning
├── setup_cube.sh                 # Cube configuration
├── generate_data.py              # Mock data generator
├── start.sh                      # Service launcher
├── langchain_cube_streamlit.py   # Main application
├── appointments.yml              # Cube model
├── services.yml                  # Cube model
├── providers.yml                 # Cube model
├── locations.yml                 # Cube model
├── campaigns.yml                 # Cube model
├── patients.yml                  # Cube model
└── period_over_period.yml        # Cube model
```