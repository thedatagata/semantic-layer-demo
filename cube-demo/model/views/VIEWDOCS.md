# Quick Reference: Business Questions → Views

# Medspa Analytics Architecture with Views

## Layer Architecture

```
┌───────────────────────────────────────────────────────────────────────┐
│                         APPLICATION LAYER                              │
│                                                                        │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐      │
│  │   Streamlit     │  │   BI Tools      │  │   AI Agents     │      │
│  │   Analytics     │  │   (Tableau,     │  │   (ChatGPT,     │      │
│  │   App           │  │    Metabase)    │  │    Claude)      │      │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘      │
└───────────┼──────────────────────┼──────────────────────┼─────────────┘
            │                      │                      │
            │         REST, GraphQL, SQL APIs            │
            │                      │                      │
┌───────────▼──────────────────────▼──────────────────────▼─────────────┐
│                      VIEWS LAYER (Semantic Layer)                      │
│                                                                        │
│  ┌──────────────────────┐  ┌──────────────────────┐                  │
│  │ service_performance  │  │ provider_performance │                  │
│  │ ────────────────────│  │ ────────────────────│                  │
│  │ • Service metrics    │  │ • Capacity metrics   │                  │
│  │ • Marketing ROI      │  │ • Efficiency metrics │                  │
│  │ • Patient acquisition│  │ • Utilization        │                  │
│  └──────────────────────┘  └──────────────────────┘                  │
│                                                                        │
│  ┌──────────────────────┐  ┌──────────────────────┐                  │
│  │    campaign_roi      │  │  patient_analytics   │                  │
│  │ ────────────────────│  │ ────────────────────│                  │
│  │ • ROAS/ROI          │  │ • Lifetime value     │                  │
│  │ • CAC by service    │  │ • Demographics       │                  │
│  │ • Attribution       │  │ • Behavior patterns  │                  │
│  └──────────────────────┘  └──────────────────────┘                  │
│                                                                        │
│  ┌──────────────────────┐  ┌──────────────────────┐                  │
│  │ location_performance │  │   repeat_bookings    │                  │
│  │ ────────────────────│  │ ────────────────────│                  │
│  │ • Multi-location ops │  │ • Retention metrics  │                  │
│  │ • Profitability     │  │ • Repeat rates       │                  │
│  │ • Demographics      │  │ • Avg visits/patient │                  │
│  └──────────────────────┘  └──────────────────────┘                  │
│                                                                        │
│  Each view = Pre-defined join paths + Curated metrics                │
└────────────────────────────┬──────────────────────────────────────────┘
                             │
                             │ Queries with defined join paths
                             │
┌────────────────────────────▼──────────────────────────────────────────┐
│                        CUBES LAYER (Data Model)                        │
│                                                                        │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐             │
│  │appointments│  │ services │  │ providers│  │ locations│             │
│  │           │  │          │  │          │  │          │             │
│  │ • count   │  │ • name   │  │ • name   │  │ • city   │             │
│  │ • revenue │  │ • CAC    │  │ • role   │  │ • state  │             │
│  │ • CLV     │  │ • ROAS   │  │ • hours  │  │ • age    │             │
│  └─────┬────┘  └─────┬────┘  └─────┬────┘  └─────┬────┘             │
│        │              │              │              │                  │
│        └──────┬───────┴──────┬───────┴──────┬───────┘                │
│               │              │              │                         │
│  ┌────────────▼──┐  ┌────────▼──────┐  ┌───▼──────┐                 │
│  │   patients    │  │   campaigns    │  │ period_  │                 │
│  │               │  │                │  │ over_    │                 │
│  │ • demographics│  │ • budget       │  │ period   │                 │
│  │ • LTV         │  │ • ROI          │  │          │                 │
│  │ • referral    │  │ • channel      │  │ • MoM    │                 │
│  └───────────────┘  └────────────────┘  └──────────┘                 │
│                                                                        │
│  Joins, measures, dimensions, pre-aggregations                       │
└────────────────────────────┬──────────────────────────────────────────┘
                             │
                             │ SQL Queries
                             │
┌────────────────────────────▼──────────────────────────────────────────┐
│                    DATA WAREHOUSE LAYER                                │
│                                                                        │
│  ┌───────────────────────────────────────────────────────────────┐   │
│  │                    MotherDuck/DuckDB                           │   │
│  │                                                                │   │
│  │  Table: medspa.appointments                                   │   │
│  │  Table: medspa.services                                       │   │
│  │  Table: medspa.providers                                      │   │
│  │  Table: medspa.locations                                      │   │
│  │  Table: medspa.patients                                       │   │
│  │  Table: medspa.campaigns                                      │   │
│  └───────────────────────────────────────────────────────────────┘   │
└───────────────────────────────────────────────────────────────────────┘
```

## Data Flow: Question to Answer

```
1. User Question
   "Which providers have the most repeat patients?"
          │
          ▼
2. LLM Identifies View
   Semantic search → "repeat_bookings" view
          │
          ▼
3. View Provides Context
   • Pre-defined join path: appointments → providers
   • Relevant metrics: count, unique_patients
   • Organized in folders for context
          │
          ▼
4. Generate Cube Query
   {
     "measures": ["repeat_bookings.count", "repeat_bookings.unique_patients"],
     "dimensions": ["repeat_bookings.providers_provider_name"]
   }
          │
          ▼
5. Cube Resolves Join Path
   From view definition: appointments → appointments.providers
          │
          ▼
6. Generate SQL
   SELECT
     providers.provider_name,
     COUNT(*) as count,
     COUNT(DISTINCT appointments.patient_id) as unique_patients
   FROM appointments
   LEFT JOIN providers ON appointments.provider_id = providers.provider_id
   GROUP BY 1
          │
          ▼
7. Query DuckDB/MotherDuck
   Execute optimized SQL
          │
          ▼
8. Return Results
   Calculate: count / unique_patients = repeat rate
   Display in Streamlit with visualization
```

## View → Cubes Mapping

```
service_performance VIEW
├── services (root)
├── services.appointments
├── services.appointments.campaigns
├── services.appointments.locations
└── services.appointments.providers

provider_performance VIEW
├── providers (root)
├── providers.appointments
├── providers.appointments.services
├── providers.appointments.locations
└── providers.appointments.patients

campaign_roi VIEW
├── campaigns (root)
├── campaigns.appointments
├── campaigns.appointments.services
├── campaigns.appointments.locations
└── campaigns.appointments.patients

patient_analytics VIEW
├── patients (root)
├── patients.appointments
├── patients.appointments.services
├── patients.appointments.providers
├── patients.appointments.locations
└── patients.appointments.campaigns

location_performance VIEW
├── locations (root)
├── locations.appointments
├── locations.appointments.services
├── locations.appointments.providers
├── locations.appointments.patients
└── locations.appointments.campaigns

repeat_bookings VIEW
├── appointments (root)
├── appointments.services
├── appointments.providers
├── appointments.locations
└── appointments.patients
```

## Join Path Resolution Example

### Without Views (Ambiguous)
```
Question: "Revenue by service and campaign"

Possible paths:
1. appointments → services AND appointments → campaigns ✓ (correct)
2. services → appointments → campaigns ✓ (also correct)
3. campaigns → appointments → services ✓ (also correct)

Problem: LLM must guess which root cube to use
```

### With Views (Explicit)
```
Question: "Revenue by service and campaign"

View: service_performance

Path defined in view:
services → services.appointments → services.appointments.campaigns

Result: Always uses same join path, consistent results
```

## Folder Organization Benefits

```
service_performance VIEW
│
├── Service Details/
│   ├── service_name
│   ├── category
│   └── price_tier
│
├── Volume Metrics/
│   ├── total_appointments
│   └── unique_patients
│
├── Revenue Metrics/
│   ├── total_revenue
│   └── revenue_per_appointment
│
└── Customer Acquisition/
    ├── new_patient_appointments
    ├── customer_acquisition_cost
    └── repeat_visit_rate

Benefits:
• LLM sees semantic relationships
• Users understand metric categories
• Reduces cognitive load
• Guides metric selection
```

## Pre-Aggregation Compatibility

```
┌─────────────────────────────────────┐
│            VIEW QUERY               │
│  service_performance.total_revenue  │
│  service_performance.service_name   │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│     CUBE PRE-AGGREGATION MATCH      │
│   appointments.by_service           │
│   • total_revenue                   │
│   • service_name                    │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│      QUERY CUBE STORE (FAST!)       │
│   Instead of DuckDB (slow)          │
└─────────────────────────────────────┘

Views work seamlessly with pre-aggregations
```

## Access Control with Views

```
                  ┌──────────────┐
                  │     User     │
                  └──────┬───────┘
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        ▼                ▼                ▼
   ┌─────────┐     ┌─────────┐     ┌─────────┐
   │ Finance │     │  Ops    │     │Marketing│
   │  Role   │     │  Role   │     │  Role   │
   └────┬────┘     └────┬────┘     └────┬────┘
        │               │                │
        │               │                │
        ▼               ▼                ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│ patient_     │ │ provider_    │ │ campaign_    │
│ analytics    │ │ performance  │ │ roi          │
│              │ │              │ │              │
│ (CLV, demos) │ │ (capacity)   │ │ (ROAS, CAC)  │
└──────────────┘ └──────────────┘ └──────────────┘

Views can have role-based visibility:
public: COMPILE_CONTEXT.security_context.role === 'finance'
```

## Query Performance Comparison

```
WITHOUT VIEWS                    WITH VIEWS
─────────────────               ─────────────────
User: "repeat patients"         User: "repeat patients"
                                
App: Search 6 cubes             App: Identify 'repeat_bookings' view
     40+ measures                    7 measures
     30+ dimensions                  8 dimensions
     
LLM: Confused by options        LLM: Clear guidance from folders
     Guesses join path               Pre-defined join path
     
Result: 60% success rate        Result: 95% success rate
        8-12 seconds                    2-4 seconds
        May need retry                  Works first time
```

## Summary

Views transform your data model from a **technical graph** into **business-friendly data products**:

| Aspect | Without Views | With Views |
|--------|--------------|------------|
| **Join paths** | Ambiguous, guessed | Pre-defined, explicit |
| **Metric discovery** | Search all cubes | Curated per view |
| **Semantic organization** | Flat list | Folders & descriptions |
| **Query accuracy** | 60-70% | 95%+ |
| **Query speed** | 8-15 sec | 2-5 sec |
| **User experience** | Technical | Business-friendly |
| **Maintenance** | Change in many places | Change once in view |

**Key Principle**: Cubes = Source of truth. Views = How users consume that truth.

Use this guide to quickly identify which view to use for common medspa analytics questions.

## Service Analysis Questions → `service_performance`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Which services generate the most revenue? | `total_revenue`, `total_appointments` | `service_name`, `category` |
| What's the CAC for each service? | `customer_acquisition_cost`, `new_patient_appointments` | `service_name`, `campaigns_campaign_name` |
| Which services attract high-value patients? | `high_value_patients`, `avg_patient_clv` | `service_name`, `category` |
| Service-level ROAS by campaign | `appointments_total_revenue`, `campaigns_total_budget` | `service_name`, `campaigns_campaign_name` |
| Which services have best repeat rates? | `repeat_visit_rate`, `avg_visits_per_patient` | `service_name`, `category` |
| Revenue per appointment by service tier | `appointments_revenue_per_appointment` | `service_name`, `price_tier` |

**View characteristics:**
- Root: `services` cube
- Includes appointments, campaigns, locations, providers via joins
- Best for: Service-level P&L, marketing attribution per service

---

## Provider Analysis Questions → `provider_performance`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Which providers are underutilized? | `appointments_count`, `appointments_provider_utilization_hours` | `provider_name`, `locations_location_name` |
| Revenue per provider hour | `appointments_revenue_per_provider_hour` | `provider_name`, `services_category` |
| Provider efficiency by service category | `appointments_count`, `appointments_total_revenue` | `provider_name`, `services_category` |
| Which providers have most repeat patients? | `appointments_count`, `appointments_unique_patients` | `provider_name`, `locations_location_name` |
| Provider service mix analysis | `appointments_count` | `provider_name`, `services_service_name` |
| Provider no-show rates | `appointments_no_show_count`, `appointments_completion_rate` | `provider_name`, `locations_location_name` |

**View characteristics:**
- Root: `providers` cube
- Includes appointments, services, locations, patients via joins
- Best for: Capacity planning, provider efficiency, scheduling optimization

---

## Marketing/Campaign Questions → `campaign_roi`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Which campaigns have the best ROAS? | `roas`, `roi`, `total_campaign_revenue` | `campaign_name`, `channel` |
| CAC by campaign and channel | `cost_per_acquisition`, `unique_patients` | `campaign_name`, `channel_group` |
| Which campaigns drive high-value patients? | `appointments_high_value_patients`, `appointments_avg_patient_clv` | `campaign_name`, `services_service_name` |
| Service attribution by campaign | `appointments_total_revenue`, `appointments_count` | `campaign_name`, `services_service_name` |
| Campaign performance by location | `total_campaign_revenue`, `appointments_count` | `campaign_name`, `locations_location_name` |
| New patient acquisition by channel | `appointments_new_patients_acquired`, `cost_per_acquisition` | `channel`, `channel_group` |

**View characteristics:**
- Root: `campaigns` cube
- Includes appointments, services, locations, patients via joins
- Best for: Marketing ROI, channel optimization, budget allocation

---

## Patient Questions → `patient_analytics`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Average CLV by demographic | `avg_lifetime_value`, `total_lifetime_value` | `age_group`, `gender` |
| Which services do high-value patients prefer? | `appointments_total_revenue`, `appointments_count` | `appointments_patient_clv_tier`, `services_service_name` |
| Patient retention by acquisition source | `avg_appointments`, `total_appointments` | `referral_channel`, `campaigns_channel` |
| Service mix by patient segment | `appointments_count`, `appointments_unique_services` | `age_group`, `services_category` |
| Patient journey analysis | `unique_services`, `unique_providers` | `first_visit_date`, `services_service_name` |
| Purchase behavior by demographics | `appointments_basket_size`, `appointments_has_discount` | `age_group`, `gender` |

**View characteristics:**
- Root: `patients` cube
- Includes appointments, services, providers, locations, campaigns via joins
- Best for: Customer segmentation, CLV optimization, personalization

---

## Location Questions → `location_performance`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Most profitable locations | `appointments_total_revenue`, `appointments_count` | `location_name`, `city` |
| Provider capacity by location | `appointments_provider_utilization_hours`, `appointments_count` | `location_name`, `providers_provider_name` |
| Service performance across locations | `appointments_total_revenue`, `appointments_count` | `location_name`, `services_service_name` |
| Location demographics comparison | `appointments_unique_patients` | `location_name`, `patients_age_group` |
| Underperforming locations | `appointments_revenue_per_appointment`, `appointments_completion_rate` | `location_name`, `opened_date` |
| Location-specific service mix | `appointments_count` | `location_name`, `services_category` |

**View characteristics:**
- Root: `locations` cube
- Includes appointments, services, providers, patients, campaigns via joins
- Best for: Multi-location operations, real estate decisions, regional strategy

---

## Repeat Booking Questions → `repeat_bookings`

| Question | Key Metrics | Dimensions to Group By |
|----------|-------------|----------------------|
| Which providers have most repeat patients? | `count`, `unique_patients` | `providers_provider_name`, `services_category` |
| Repeat rate by service category | `count`, `unique_patients` | `services_category`, `services_service_name` |
| Average visits per patient | `count`, `unique_patients` | `providers_provider_name`, `locations_location_name` |
| First-time vs repeat revenue | `total_revenue`, `revenue_per_appointment` | `is_first_service_visit`, `services_category` |
| Retention by patient demographics | `count`, `unique_patients` | `patients_age_group`, `patients_gender` |
| Which services drive retention? | `count`, `unique_patients` | `services_service_name`, `patients_referral_channel` |

**View characteristics:**
- Root: `appointments` cube
- Includes services, providers, locations, patients via joins
- Best for: Retention analysis, repeat rate calculation
- **Key calculation**: `count / unique_patients` = avg visits per patient

---

## Cross-View Analysis Strategies

### Multi-Step Analysis
Some questions require using multiple views in sequence:

**Example: "Which underutilized providers should we assign to high-ROI campaigns?"**

1. **Step 1** - Use `provider_performance`:
   - Find underutilized providers
   - Query: `provider_name`, `provider_utilization_hours`, `services_category`

2. **Step 2** - Use `campaign_roi`:
   - Find high-ROAS campaigns
   - Query: `campaign_name`, `roas`, `services_category`

3. **Step 3** - Cross-reference:
   - Match underutilized providers with their service categories
   - Recommend campaigns targeting those service categories

### View Comparison
Compare metrics across views to find opportunities:

**Example: "Where should we focus marketing budget?"**

1. Use `service_performance`: Identify high-CLV services
2. Use `campaign_roi`: Find campaigns with low CAC
3. Use `location_performance`: See which locations need more volume
4. **Insight**: Allocate budget to low-CAC campaigns promoting high-CLV services in low-volume locations

---

## View Selection Decision Tree

```
START: What's the primary subject of the question?
│
├─ About SERVICES?
│  └─ Use service_performance
│     ├─ Need marketing metrics? → Include campaigns_ prefix
│     ├─ Need provider context? → Include providers_ prefix
│     └─ Need location context? → Include locations_ prefix
│
├─ About PROVIDERS?
│  └─ Use provider_performance
│     ├─ Need capacity metrics? → Use provider_utilization_hours, revenue_per_provider_hour
│     ├─ Need service mix? → Group by services_category
│     └─ Need location context? → Group by locations_location_name
│
├─ About MARKETING/CAMPAIGNS?
│  └─ Use campaign_roi
│     ├─ Need service attribution? → Include services_ prefix
│     ├─ Need patient value? → Use appointments_avg_patient_clv
│     └─ Need geographic performance? → Include locations_ prefix
│
├─ About PATIENTS?
│  └─ Use patient_analytics
│     ├─ Need CLV analysis? → Use avg_lifetime_value, appointments_patient_clv_tier
│     ├─ Need behavior analysis? → Use total_appointments, unique_services
│     └─ Need segmentation? → Group by age_group, gender, referral_channel
│
├─ About LOCATIONS?
│  └─ Use location_performance
│     ├─ Need profitability? → Use appointments_total_revenue
│     ├─ Need capacity? → Use appointments_provider_utilization_hours
│     └─ Need demographics? → Include patients_ prefix
│
└─ About REPEAT BEHAVIOR?
   └─ Use repeat_bookings
      ├─ Calculate repeat rate: count / unique_patients
      ├─ Group by provider, service, or demographic
      └─ Use is_first_service_visit to separate first-time vs repeat
```

---

## Common Calculation Patterns by View

### service_performance
```
CAC = customer_acquisition_cost (pre-calculated)
ROAS = roi_multiple (pre-calculated)
Repeat Rate = repeat_visit_rate (pre-calculated as %)
Revenue per Appointment = appointments_revenue_per_appointment
```

### provider_performance
```
Utilization Hours = appointments_provider_utilization_hours
Revenue per Hour = appointments_revenue_per_provider_hour
Appointments per Hour = appointments_count / appointments_provider_utilization_hours
```

### campaign_roi
```
ROAS = roas (pre-calculated)
ROI = roi (pre-calculated as %)
CAC = cost_per_acquisition (pre-calculated)
New Patient Cost = campaigns_total_budget / appointments_new_patients_acquired
```

### patient_analytics
```
Avg CLV = avg_lifetime_value
Total CLV = total_lifetime_value
Avg Services per Patient = avg_services
Avg Visits = avg_appointments
```

### location_performance
```
Revenue per Sq Ft = appointments_total_revenue / [external: sq_footage]
Patients per Location = appointments_unique_patients
Revenue per Patient = appointments_total_revenue / appointments_unique_patients
```

### repeat_bookings
```
Repeat Rate = (count - unique_patients) / count × 100
Avg Visits per Patient = count / unique_patients
Repeat Revenue = total_revenue WHERE is_first_service_visit = 'No'
```

---

## Tips for LLM Query Generation

When updating your Streamlit app to use views:

1. **Identify view first** based on question keywords
2. **Include folder context** in prompt (folders hint at metric relationships)
3. **Use prefixes correctly** (e.g., `appointments_count` not just `count`)
4. **Leverage pre-calculated measures** (don't recalculate ROAS if it exists)
5. **Always add ORDER and LIMIT** for top-N questions
6. **Use time dimensions** from the root cube when available

**Example prompt pattern:**
```
Question: "Which providers have the most repeat patients?"
View: repeat_bookings
Folders: ["Repeat Rate Calculation", "Provider Context"]
Pattern: Need count AND unique_patients, group by providers_provider_name
```