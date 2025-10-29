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