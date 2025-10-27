# Medspa Semantic Layer Demo

AI-powered business intelligence for medspa analytics using Cube semantic layer, LangChain, and Metabase.

## Overview

This project demonstrates how a well-defined semantic layer enables natural language queries over complex business data. It shows the difference between:

- **Without semantic layer**: Single-table queries, manual SQL for cross-entity questions
- **With semantic layer**: Natural language → SQL → Visualizations spanning multiple entities

### Architecture

```
User Question
     ↓
LangChain (Claude) → Generates SQL
     ↓
Cube Semantic Layer → Optimizes & Executes
     ↓
Redshift Data Warehouse
     ↓
Metabase → Visualizations
```

### Tech Stack

- **Semantic Layer**: [Cube](https://cube.dev) - defines metrics, dimensions, relationships
- **LLM**: Claude (Anthropic) via LangChain - generates SQL from natural language
- **Vector DB**: FAISS - stores Cube metadata for retrieval
- **BI Tool**: Metabase - creates visualizations
- **Data Warehouse**: Amazon Redshift
- **Python**: uv package manager, pyproject.toml

## Project Structure

```
.
├── cube/                          # Cube semantic layer
│   ├── model/
│   │   ├── appointments.yml       # Fact table
│   │   ├── services.yml           # Dimensions with subquery measures
│   │   ├── providers.yml
│   │   ├── locations.yml
│   │   ├── patients.yml
│   │   └── campaigns.yml
│   ├── docker-compose.yml
│   └── .env.example
│
├── langchain-demo/                # Python application
│   ├── langchain_cube_metabase.py # Main integration script
│   ├── pyproject.toml             # Dependencies
│   └── .env.example
│
├── mock_medspa_data/              # Generated test data
│   └── gen_mock_data.py
│
└── README.md
```

## Data Model

**Star Schema:**
- **Fact**: `appointments` (70k+ records)
- **Dimensions**: services, providers, locations, patients, campaigns

**Key Metrics:**
- Revenue (total, by category, by location, by provider)
- Patient metrics (LTV, retention, acquisition cost)
- Appointment metrics (completion rate, no-show rate)
- Campaign ROI
- Time-based rolling windows (7d, 30d, 90d)

## Prerequisites

- Docker & Docker Compose
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) package manager
- AWS Redshift access (or use included mock data generator)
- Anthropic API key

## Setup

### 1. Install uv

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### 2. Clone and Setup Python Environment

```bash
git clone <your-repo>
cd medspa-semantic-layer/langchain-demo

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # or `.venv\Scripts\activate` on Windows
uv pip install -e .
```

### 3. Configure Cube

```bash
cd ../cube

# Copy environment template
cp .env.example .env

# Edit .env with your Redshift credentials
# CUBEJS_DB_HOST=your-redshift-host
# CUBEJS_DB_USER=your-user
# CUBEJS_DB_PASS=your-password
# CUBEJS_DB_NAME=dev
# CUBEJS_DB_SCHEMA=medspa
```

### 4. Start Cube

```bash
docker-compose up -d

# Verify Cube is running
open http://localhost:4000
```

### 5. Setup Metabase

```bash
# Start Metabase
docker run -d -p 3000:3000 --name metabase metabase/metabase

# Wait ~30 seconds for startup
open http://localhost:3000

# Initial setup:
# 1. Create admin account
# 2. Add database:
#    - Type: PostgreSQL
#    - Host: host.docker.internal (or your machine IP)
#    - Port: 15432
#    - Database: db
#    - User: cube
#    - Password: cube_password
# 3. Sync schema
```

### 6. Configure Python Application

```bash
cd ../langchain-demo

# Copy environment template
cp .env.example .env

# Edit .env
# ANTHROPIC_API_KEY=sk-ant-...
# METABASE_USER=your-email@example.com
# METABASE_PASSWORD=your-password
```

## Usage

### Generate Mock Data (Optional)

```bash
cd mock_medspa_data
python gen_mock_data.py

# Load to Redshift (modify connection string)
# ...or use included dlt pipelines
```

### Run the Demo

```bash
cd langchain-demo
source .venv/bin/activate
python langchain_cube_metabase.py
```

### Example Questions

```
What are the top 5 revenue generating services?
Which providers see the most patients?
What's the campaign ROI by channel?
Show me revenue trends for the last 30 days
Which locations have the highest patient retention?
What's the average revenue per visit by age group?
```

The system will:
1. Generate SQL from your natural language question
2. Execute against Cube
3. Create Metabase visualization
4. Return link to view chart

## How It Works

### 1. Semantic Layer (Cube)

Cube defines:
- **Measures**: Pre-aggregated metrics (total_revenue, unique_patients)
- **Dimensions**: Attributes for grouping/filtering (service_name, provider_name)
- **Joins**: Relationships between tables (appointments → services)
- **Subquery dimensions**: Aggregate measures in dimension cubes

Example from `services.yml`:
```yaml
dimensions:
  - name: total_revenue
    sql: "{appointments.revenue}"
    type: number
    sub_query: true

measures:
  - name: revenue_last_30d
    sql: "{appointments.revenue}"
    type: sum
    rolling_window:
      trailing: 30 day
```

### 2. LangChain Integration

1. **Metadata Loading**: Cube's `/v1/meta` endpoint → document per measure/dimension
2. **Vector Search**: FAISS retrieves relevant schema for user question
3. **SQL Generation**: Claude generates Cube-compatible SQL
4. **Execution**: Query runs against Cube's SQL API
5. **Visualization**: Metabase API creates chart

### 3. Vector Store

Each Cube measure/dimension becomes a document:
```python
{
  "page_content": "Measure: Total Revenue\nType: sum\nTable: services",
  "metadata": {
    "table_name": "services",
    "column_name": "services.total_revenue",
    "column_member_type": "measure"
  }
}
```

FAISS retrieves relevant columns for the query context.

## Key Patterns

### Subquery Dimensions

Bring measures from fact table into dimension cubes:
```yaml
# providers.yml
joins:
  - name: appointments
    sql: "{CUBE}.provider_id = {appointments.provider_id}"
    relationship: one_to_many

dimensions:
  - name: total_revenue
    sql: "{appointments.revenue}"
    type: number
    sub_query: true
```

Query: `SELECT provider_name, total_revenue FROM providers`

### Rolling Windows

Time-based aggregations:
```yaml
measures:
  - name: revenue_last_30d
    sql: "{appointments.revenue}"
    type: sum
    rolling_window:
      trailing: 30 day
```

### Star Schema Pattern

All dimensions join to `appointments` fact table. LangChain prompt teaches this:
- Appointments = aggregations
- Dimensions = grouping/filtering
- Pattern: `SELECT dim.name, dim.measure FROM dim`

## Troubleshooting

**Cube connection error:**
```bash
# Check Cube logs
docker-compose logs -f cube

# Verify Redshift connectivity
psql -h your-host -U your-user -d dev
```

**Metabase connection fails:**
```bash
# Check SQL API port is exposed
docker-compose ps

# Test SQL API
psql -h localhost -p 15432 -U cube -d db
```

**Vector store issues:**
```bash
# Delete and regenerate
rm -rf vectorstore.pkl
python langchain_cube_metabase.py
# Type: reload
```

**SQL generation errors:**
- Check Cube model has no compile errors: http://localhost:4000
- Verify measure names match in subquery dimensions
- Check joins are defined from dimension → appointments

## Demo Script

**1. Show Current Limitations (5 min)**
- Query single table in Metabase: "How many appointments?"
- Try cross-entity question: "Revenue by service category by location" → Requires manual SQL

**2. Natural Language Queries (10 min)**
Run through langchain_cube_metabase.py:
- "Top 5 revenue services" → Bar chart
- "Which providers see most patients" → Rankings
- "Campaign ROI by channel" → Comparison
- "Revenue last 30 days by location" → Time-based

**3. Show the Semantic Layer (5 min)**
- Open Cube playground: http://localhost:4000
- Show cube definitions in `model/`
- Explain how subquery dimensions work
- Show generated SQL in Metabase

**Key Message**: "Semantic layer makes complex queries simple and enables true self-service BI."

## Development

**Add new measure:**
```yaml
# appointments.yml
measures:
  - name: my_new_metric
    sql: column_name
    type: sum
```

Restart Cube, reload vector store in script.

**Add new dimension cube:**
1. Create `model/my_dimension.yml`
2. Add join to appointments
3. Add subquery dimensions
4. Restart Cube

**Modify prompts:**
Edit `generate_sql()` function in `langchain_cube_metabase.py`

## Resources

- [Cube Docs](https://cube.dev/docs)
- [LangChain Cube Integration](https://cube.dev/docs/product/apis-integrations/langchain)
- [Metabase API](https://www.metabase.com/docs/latest/api-documentation)
- [Subquery Dimensions](https://cube.dev/docs/schema/reference/cube#dimensions)

## License

MIT