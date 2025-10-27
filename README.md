# Medspa Semantic Layer Demo

AI-powered business intelligence demonstrating how semantic layers enable natural language queries over complex business data.

## The Problem

Traditional BI tools require:
- Manual SQL for cross-entity queries
- Deep database knowledge
- Separate queries for each data source
- Limited self-service capabilities

**Result**: Business users depend on data teams for insights.

## The Solution

A semantic layer abstracts complexity and enables true self-service:

```
"What are the top 5 revenue generating services?"
                    ↓
         [LangChain + Claude]
                    ↓
              Generated SQL
                    ↓
         [Cube Semantic Layer]
                    ↓
    Optimized query execution
                    ↓
        [Metabase Visualization]
```

## Architecture

```
┌─────────────────────────────────────────────┐
│  Natural Language Interface                 │
│  (LangChain + Claude 4.5)                  │
└─────────────────┬───────────────────────────┘
                  ↓
┌─────────────────────────────────────────────┐
│  Semantic Layer (Cube)                      │
│  • Metrics definitions                      │
│  • Dimension relationships                  │
│  • Pre-aggregations                         │
│  • Access control                           │
└─────────────────┬───────────────────────────┘
                  ↓
┌─────────────────────────────────────────────┐
│  Data Warehouse (Redshift)                  │
│  Star schema: 1 fact + 6 dimensions         │
│  70k+ appointments, 20k+ patients           │
└─────────────────────────────────────────────┘
                  ↓
┌─────────────────────────────────────────────┐
│  Visualization (Metabase)                   │
│  Auto-generated charts from queries         │
└─────────────────────────────────────────────┘
```

## Key Benefits

**For Business Users:**
- Ask questions in plain English
- Get instant visualizations
- No SQL knowledge required
- Self-service analytics

**For Data Teams:**
- Define metrics once, use everywhere
- Consistent business logic
- Centralized access control
- Reduced ad-hoc query requests

**For Leadership:**
- Faster time to insights
- Lower training costs
- Scalable analytics architecture
- ROI on existing BI tools

## What This Demonstrates

1. **Natural Language → SQL**: LangChain + Claude generates queries from questions
2. **Semantic Layer Value**: Complex joins and calculations abstracted away
3. **Consistent Metrics**: Revenue, LTV, ROI defined once across all tools
4. **Self-Service BI**: Non-technical users query multi-entity data
5. **Modern Data Stack**: Vector DB + LLM + Semantic Layer + BI Tool

## Data Model

**Star Schema:**
- **Fact Table**: `appointments` (70k records)
- **Dimensions**: services, providers, locations, patients, campaigns

**Key Metrics:**
- Revenue (total, by segment, rolling windows)
- Patient LTV and retention
- Appointment completion rates
- Campaign ROI
- Provider utilization

**Advanced Features:**
- Subquery dimensions (aggregate measures in dimensions)
- Rolling windows (7d, 30d, 90d)
- Calculated measures (ROI, cost per acquisition)

## Project Structure

```
.
├── cube/                    # Semantic layer (see cube/README.md)
├── langchain-demo/          # Python app (see langchain-demo/README.md)
├── mock-data/               # Data generator (see mock-data/README.md)
└── README.md               # This file
```

## Quick Start

```bash
# 1. Generate mock data
cd mock-data
# See mock-data/README.md

# 2. Setup Cube
cd ../cube
# See cube/README.md

# 3. Run LangChain demo
cd ../langchain-demo
# See langchain-demo/README.md
```

## Example Questions

```
What are the top 5 revenue generating services?
Which providers see the most patients?
Show campaign ROI by marketing channel
What's our patient retention rate by age group?
How many appointments in the last 30 days by location?
Which services have the highest profit margins?
```

## Technical Stack

- **Semantic Layer**: Cube (YAML data models)
- **LLM**: Claude 4.5 Sonnet (Anthropic)
- **Orchestration**: LangChain
- **Vector Store**: FAISS (metadata retrieval)
- **Embeddings**: HuggingFace (sentence-transformers)
- **Data Warehouse**: Amazon Redshift
- **BI Tool**: Metabase
- **Mock Data**: Faker + dlt
- **Package Manager**: uv

## Use Cases

**Medspa/Healthcare:**
- Patient analytics and retention
- Provider performance
- Service revenue optimization
- Marketing campaign effectiveness

**Adaptable To:**
- E-commerce (products, customers, orders)
- SaaS (users, subscriptions, usage)
- Retail (stores, inventory, sales)
- Any star schema data model

## Key Learnings

1. **Semantic layers are critical for LLM-powered BI** - Without proper abstractions, LLMs generate incorrect SQL or require complex prompt engineering

2. **Subquery dimensions enable dimensional analysis** - Bring fact table metrics into dimensions for queries like "revenue by service"

3. **Vector search improves context retrieval** - Metadata embeddings help find relevant measures/dimensions for each question

4. **Prompt engineering matters** - Teaching the LLM about star schemas and join patterns reduces errors

5. **Incremental adoption** - Start with simple metrics, add complexity as users gain confidence

## Considerations

**Performance:**
- Pre-aggregations recommended for production
- Rolling windows require time dimension in queries
- Vector search adds ~100ms latency

**Data Quality:**
- Semantic layer enforces consistent definitions
- Garbage in, garbage out still applies
- Monitor generated SQL for accuracy

**User Training:**
- Start with example questions
- Show how to phrase queries effectively
- Iterate on prompt templates based on user patterns

**Security:**
- Row-level security via Cube
- API authentication required for production
- Audit trail for generated queries

## Future Enhancements

- [ ] Pre-aggregations for performance
- [ ] Row-level security by user role
- [ ] Query history and favorites
- [ ] Streaming results for large datasets
- [ ] Multi-tenant support
- [ ] Custom visualizations
- [ ] Slack/Teams integration
- [ ] Scheduled reports

## Resources

- [Cube Documentation](https://cube.dev/docs)
- [LangChain Cube Integration](https://cube.dev/docs/product/apis-integrations/langchain)
- [Semantic Layer Sync](https://cube.dev/docs/product/workspace/semantic-layer-sync)

## License

MIT