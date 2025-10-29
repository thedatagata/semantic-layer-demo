# Cube Query Guide

Guide for querying different cubes in the medspa analytics platform.

## Cube Selection

### appointments (Default - 95% of queries)
**Use for:** Revenue, services, locations, providers, campaigns, patient demographics

**Example questions:**
- "What are the top 5 services by revenue?"
- "Show revenue by location"
- "Which providers generate the most revenue?"
- "What's the average revenue per appointment?"
- "How do campaigns perform by ROI?"
- "What age groups book the most appointments?"
- "Show revenue by service category"

**Sample SQL:**
```sql
SELECT appointments.service_name, appointments.total_revenue 
FROM appointments 
GROUP BY 1 
ORDER BY 2 DESC 
LIMIT 5
```

---

### patient_retention (Retention analysis only)
**Use for:** Cohort retention rates, retention by month

**Trigger words:** "retention", "cohort", "how many patients come back"

**Example questions:**
- "What's our retention rate by cohort month?"
- "Show retention rates over time"
- "What percentage of patients return?"
- "Cohort retention analysis"

**Sample SQL:**
```sql
SELECT patient_retention.cohort_month, patient_retention.retention_rate 
FROM patient_retention 
GROUP BY 1
```

---

### active_patients (Active user metrics only)
**Use for:** DAU/WAU/MAU (daily/weekly/monthly active patients)

**Trigger words:** "active patients", "DAU", "WAU", "MAU", "how many patients this month"

**Example questions:**
- "How many active patients do we have?"
- "Show monthly active patients over time"
- "What's our WAU to MAU ratio?"
- "Daily active patients trend"

**Sample SQL:**
```sql
SELECT active_patients.appointment_date, active_patients.monthly_active_patients 
FROM active_patients
```

---

### period_over_period (Month-over-month growth only)
**Use for:** MoM comparisons, growth rates

**Trigger words:** "month over month", "MoM", "compared to last month", "growth rate"

**Example questions:**
- "What's our month over month revenue growth?"
- "Show MoM appointment growth"
- "Compare this month to last month"
- "Revenue growth rate"

**Sample SQL:**
```sql
SELECT period_over_period.appointment_date, 
       period_over_period.revenue_mom_ratio,
       period_over_period.current_month_revenue,
       period_over_period.previous_month_revenue
FROM period_over_period
```

---

## Quick Reference

| Question Type | Use This Cube |
|--------------|---------------|
| Revenue by X | appointments |
| Services | appointments |
| Locations | appointments |
| Providers | appointments |
| Campaigns | appointments |
| Demographics | appointments |
| Retention rate | patient_retention |
| Cohorts | patient_retention |
| Active patients | active_patients |
| DAU/WAU/MAU | active_patients |
| MoM growth | period_over_period |
| Compare months | period_over_period |

---

## Testing Different Cubes

Start langchain_cube.py and try these:

```bash
# General queries (appointments)
Question: What are the top 5 services by revenue?
Question: Show me revenue by location
Question: Which marketing campaigns had the best ROI?

# Retention queries (patient_retention)
Question: What's our retention rate by cohort?
Question: Show patient retention over time

# Active patients (active_patients)
Question: How many monthly active patients do we have?
Question: Show me the WAU to MAU ratio

# Growth queries (period_over_period)
Question: What's our month over month revenue growth?
Question: Show MoM appointment trends
```

---

## Pro Tips

1. **Default to appointments** - When in doubt, the appointments cube has everything
2. **Be specific for special cubes** - Use keywords like "retention", "active", "MoM" to trigger specific cubes
3. **Combine metrics** - You can query multiple measures from the same cube
4. **Time dimensions** - Most cubes have date fields for trending

---

## Updated langchain_cube.py

The updated file now includes better cube selection logic. The LLM will:
- Default to appointments for general queries
- Only use special cubes when specific keywords are detected
- Provide better SQL generation with proper cube context