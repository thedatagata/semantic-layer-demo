# Mock Medspa Data Generator

Generates realistic medspa business data using Faker and loads it to AWS Redshift using dlt.

## Overview

Creates a complete medspa dataset with:
- **20,000 patients** with demographics and referral sources
- **70,000+ appointments** with realistic booking patterns
- **25 services** across injectables, laser, and facial treatments
- **7 providers** (MDs, RNs, aestheticians)
- **3 locations** in Charlotte metro area
- **15 marketing campaigns** with budgets and attribution

## Data Model

**Star Schema:**
```
fact_appointments (70k rows)
├── dim_patients (20k)
├── dim_services (25)
├── dim_providers (7)
├── dim_locations (3)
└── dim_campaigns (15)
```

## Setup

### Install Dependencies

```bash
cd mock-data

# Using uv
uv venv
source .venv/bin/activate
uv pip install -e .

# Or using pip
pip install faker pandas dlt[redshift]
```

### Configuration

```bash
cp .env.example .env
```

Edit `.env`:
```bash
# AWS Credentials
AWS_ACCESS_KEY_ID=your-key
AWS_SECRET_ACCESS_KEY=your-secret
AWS_REGION=us-east-2

# Redshift
REDSHIFT_HOST=your-cluster.region.redshift-serverless.amazonaws.com
REDSHIFT_PORT=5439
REDSHIFT_DATABASE=dev
REDSHIFT_SCHEMA=medspa
REDSHIFT_USER=your-user
REDSHIFT_PASSWORD=your-password

# S3 (for dlt staging)
S3_BUCKET=your-bucket-name
```

## Generate Data

### Option 1: All at Once

```bash
python gen_mock_data.py
```

Creates parquet files in `mock_medspa_data/`:
- `dim_services.parquet`
- `dim_locations.parquet`
- `dim_providers.parquet`
- `dim_campaigns.parquet`
- `dim_patients.parquet`
- `fact_appointments.parquet`

### Option 2: Load Directly to Redshift

```bash
# Load dimensions
python load_services_pipeline.py
python load_locations_pipeline.py
python load_providers_pipeline.py
python load_campaigns_pipeline.py
python load_patients_pipeline.py

# Load fact table
python load_appointments_pipeline.py
```

## Data Characteristics

### Patients
- **Age distribution**: 85% female, ages 21-75 (weighted toward 30-50)
- **Geographic**: Charlotte metro zip codes
- **Referral sources**: Google (25%), Instagram (20%), Facebook (15%), Referrals (22%), other
- **Behavior**: 60% are regulars (3-15 visits), 40% are one-timers (1-3 visits)

### Appointments
- **Date range**: 2 years of historical data
- **Status distribution**: 87% completed, 5% no-show, 6% cancelled, 2% rescheduled
- **Revenue**: Realistic pricing with 25% appointments having 10-25% discounts
- **Patterns**: Regular patients visit every 60-180 days, one-timers every 180-365 days

### Services
- **Injectables**: Botox, Dysport, fillers ($250-$800)
- **Laser**: Hair removal, skin resurfacing ($300-$1200)
- **Facial treatments**: Chemical peels, facials ($100-$400)
- **Units**: Injectables sold in multi-unit packages

### Marketing Campaigns
- **Channels**: Paid Search, Paid Social, Email, Referral, Promotion
- **Budgets**: $500-$5000 per campaign
- **Attribution**: 20% of appointments linked to campaigns
- **ROI**: Varies by channel and timing

## Data Quality

**Realistic patterns:**
- Provider specialization (MDs do injectables, aestheticians do facials)
- Location distribution (60% main location, 25/15% for others)
- Seasonal trends in appointment booking
- Age-appropriate service selection
- Discount frequency and amounts

**Referential integrity:**
- All foreign keys valid
- No orphaned records
- Proper date ranges

## Customization

Edit `gen_mock_data.py`:

```python
# Change data volume
num_patients = 50000  # Default: 20000

# Adjust date range
START_DATE = datetime(2023, 1, 1)
END_DATE = datetime(2024, 12, 31)

# Modify service mix
# Edit generate_services() function
```

## DLT Pipeline Details

**Advantages of dlt:**
- Automatic schema inference
- Incremental loading
- S3 staging for large datasets
- Type coercion and validation
- Pipeline state management

**Write dispositions:**
- Dimensions: `replace` (full refresh)
- Fact: `append` or `replace`

**Performance:**
- 20k patients: ~5 seconds
- 70k appointments: ~30 seconds
- Uses S3 staging for optimal Redshift COPY performance

## Verify Data

```sql
-- Connect to Redshift
psql -h your-host -U your-user -d dev

-- Check record counts
SELECT 'patients' as table_name, COUNT(*) FROM medspa.patients
UNION ALL
SELECT 'appointments', COUNT(*) FROM medspa.appointments
UNION ALL
SELECT 'services', COUNT(*) FROM medspa.services;

-- Sample revenue by service
SELECT 
    s.service_name,
    COUNT(*) as appointments,
    SUM(a.revenue) as total_revenue
FROM medspa.appointments a
JOIN medspa.services s ON a.service_id = s.service_id
WHERE a.status = 'Completed'
GROUP BY s.service_name
ORDER BY total_revenue DESC
LIMIT 10;
```

## Troubleshooting

**Import errors:**
```bash
pip install faker pandas pyarrow dlt[redshift]
```

**S3 access denied:**
- Verify AWS credentials in `.env`
- Check IAM permissions for S3 bucket
- Ensure bucket exists in same region

**Redshift connection fails:**
- Verify security group allows inbound on port 5439
- Check VPC settings for Redshift Serverless
- Test connection: `psql -h host -U user -d dev`

**Schema not found:**
```sql
CREATE SCHEMA IF NOT EXISTS medspa;
```

**Slow loading:**
- dlt uses S3 staging for optimal performance
- For very large datasets, increase COPY parallelism
- Check Redshift workload management (WLM) settings

## Output Example

```
Generating Medspa Dataset
============================================================

1. Generating services...
   ✓ Saved 25 services

2. Generating locations...
   ✓ Saved 3 locations

3. Generating providers...
   ✓ Saved 7 providers

4. Generating campaigns...
   ✓ Saved 15 campaigns

5. Generating patients...
   ✓ Saved 20,000 patients

6. Generating appointments...
  Processing patient 2000/20000...
  Processing patient 4000/20000...
  ...
   ✓ Saved 72,451 appointments

============================================================
Dataset Summary
============================================================
Patients:     20,000
Appointments: 72,451
Date Range:   2023-01-01 to 2024-12-31
Total Revenue: $8,451,234.50
Avg Revenue per Completed Appt: $128.45
Completion Rate: 87.0%

✓ All files saved to mock_medspa_data/
```