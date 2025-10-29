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