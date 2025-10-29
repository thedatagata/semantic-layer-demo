"""
Medspa Business Intelligence - Owner Dashboard
"""
import os
import json
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
from pathlib import Path
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

load_dotenv()

CUBE_API_URL = os.getenv("CUBE_API_URL", "http://localhost:4000")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")

st.set_page_config(page_title="Medspa Business Intelligence", layout="wide")


@st.cache_resource
def load_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    
    if Path("./chroma_db").exists():
        return Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
    
    response = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta")
    meta = response.json()
    
    documents = []
    for cube in meta.get('cubes', []):
        for measure in cube.get('measures', []):
            documents.append(Document(
                page_content=f"{measure.get('title', measure['name'])} {measure.get('description', '')}",
                metadata={'table_name': cube['name'], 'column_name': measure['name'], 'column_member_type': 'measure'}
            ))
        for dimension in cube.get('dimensions', []):
            documents.append(Document(
                page_content=f"{dimension.get('title', dimension['name'])} {dimension.get('description', '')}",
                metadata={'table_name': cube['name'], 'column_name': dimension['name'], 'column_member_type': 'dimension'}
            ))
    
    vectorstore = Chroma.from_documents(documents=documents, embedding=embeddings, persist_directory="./chroma_db")
    return vectorstore


@st.cache_resource
def get_llm():
    return ChatAnthropic(model="claude-sonnet-4-5-20250929", temperature=0, api_key=ANTHROPIC_API_KEY)


def generate_cube_query(question: str, vectorstore, llm) -> dict:
    """Generate Cube query from business question"""
    column_docs = vectorstore.similarity_search(question, k=25)
    
    measures = [doc.metadata['column_name'] for doc in column_docs if doc.metadata.get('column_member_type') == 'measure'][:15]
    dimensions = [doc.metadata['column_name'] for doc in column_docs if doc.metadata.get('column_member_type') == 'dimension'][:15]
    
    prompt = f"""Generate Cube JSON query for this medspa business question: "{question}"

Available measures: {", ".join(measures)}
Available dimensions: {", ".join(dimensions)}

**BUSINESS QUESTION PATTERNS:**

Revenue Questions → appointments cube with revenue measures
- "top revenue services" → appointments.total_revenue by appointments.service_name
- "revenue by location" → appointments.total_revenue by appointments.location_name
- "revenue trends" → appointments.total_revenue by appointments.appointment_date

Marketing ROI → campaigns cube or appointments with campaign dimensions
- "marketing ROI" → campaigns.roi, campaigns.roas by campaigns.campaign_name
- "best marketing channels" → appointments.total_revenue by appointments.campaign_channel
- "cost per customer" → appointments.unique_patients + appointments with campaign dimensions

Provider Performance → appointments cube with provider dimensions
- "top providers" → appointments.total_revenue by appointments.provider_name
- "provider efficiency" → appointments.revenue_per_provider_hour by appointments.provider_name
- "underutilized staff" → appointments.count by appointments.provider_name, order asc

Customer Behavior → appointments cube with patient dimensions
- "repeat customers" → appointments.count and appointments.unique_patients by dimension
- "customer demographics" → appointments by appointments.patient_age_group, patient_gender
- "customer lifetime value" → appointments.avg_patient_clv by dimension

Service Portfolio → services cube or appointments by service
- "most profitable services" → appointments.total_revenue by appointments.service_name
- "service adoption" → appointments.count by appointments.service_name
- "service combinations" → appointments by service_name and patient_id patterns

Operational Efficiency → appointments cube
- "capacity utilization" → appointments.provider_utilization_hours by location/provider
- "no-show rates" → appointments.no_show_count and appointments.count
- "discount impact" → appointments.total_discount by dimension

**RULES:**
- Always include ORDER BY for rankings (desc for top performers, asc for underperformers)
- Add LIMIT 20 for list queries
- For "compare" questions, include multiple dimensions
- For trends, include time dimension with granularity
- Never use subquery dimensions like patients.lifetime_value
- Use appointments.revenue_per_appointment for fair comparisons

Return ONLY valid JSON:"""
    
    response = llm.invoke(prompt)
    query_str = response.content.strip().replace('```json', '').replace('```', '').strip()
    return json.loads(query_str)


def query_cube(cube_query: dict, max_retries: int = 5) -> pd.DataFrame:
    """Query Cube API with retry"""
    for attempt in range(max_retries):
        response = requests.post(f"{CUBE_API_URL}/cubejs-api/v1/load", json={"query": cube_query})
        response.raise_for_status()
        result = response.json()
        
        if 'error' in result and result['error'] == 'Continue wait':
            if attempt < max_retries - 1:
                st.info(f"Query in progress, retrying ({attempt + 1}/{max_retries})...")
                continue
            else:
                st.error("⏱️ Query timeout. Try adding date filters or limiting results.")
                raise Exception("Query timeout")
        
        if 'error' in result:
            raise Exception(f"Cube error: {result['error']}")
        
        if 'data' in result:
            data = result['data']
        elif 'results' in result and len(result['results']) > 0:
            data = result['results'][0]['data']
        else:
            raise Exception(f"Unexpected response: {result}")
        
        return pd.DataFrame(data)
    
    raise Exception("Max retries exceeded")


def create_chart(df: pd.DataFrame, question: str):
    """Auto-generate chart"""
    if df.empty:
        return None
    
    time_cols = [c for c in df.columns if any(kw in c.lower() for kw in ['date', 'time', 'month', 'year'])]
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
    
    is_time_query = any(kw in question.lower() for kw in ['over time', 'trend', 'month', 'growth'])
    
    if (time_cols and numeric_cols) or (is_time_query and len(df) > 2):
        x_col = time_cols[0] if time_cols else df.columns[0]
        y_col = numeric_cols[0]
        return px.line(df, x=x_col, y=y_col, title=question, markers=True)
    elif categorical_cols and numeric_cols:
        return px.bar(df.head(20), x=categorical_cols[0], y=numeric_cols[0], title=question)
    elif len(numeric_cols) >= 2:
        return px.scatter(df, x=numeric_cols[0], y=numeric_cols[1], title=question)
    return None


def generate_insights(question: str, df: pd.DataFrame, cube_query: dict, llm) -> str:
    """Generate business insights and recommendations"""
    sample = df.head(15).to_dict('records')
    
    prompt = f"""You are a business consultant analyzing medspa performance data. Provide actionable insights.

Business Question: {question}
Results: {len(df)} rows
Sample Data: {json.dumps(sample, default=str)}

Structure your analysis:

1. Key Finding: What does the data show? Include specific numbers and comparisons.

2. Business Impact: What does this mean for revenue, costs, or growth? Quantify when possible.

3. Recommended Actions: What should the owner do next? Be specific and prioritize by impact.

4. Questions to Explore: Suggest 1-2 follow-up analyses that would provide additional insight.

Be direct, quantitative, and action-oriented. Think like a business owner, not a data analyst."""
    
    return llm.invoke(prompt).content


def suggest_followups(question: str, df: pd.DataFrame) -> list:
    """Suggest business-relevant follow-up questions"""
    suggestions = []
    
    has_provider = any('provider' in col.lower() for col in df.columns)
    has_service = any('service' in col.lower() for col in df.columns)
    has_location = any('location' in col.lower() for col in df.columns)
    has_campaign = any('campaign' in col.lower() for col in df.columns)
    has_revenue = any('revenue' in col.lower() for col in df.columns)
    
    # Revenue-focused drill-downs
    if 'revenue' in question.lower():
        if has_service:
            suggestions.append("Which marketing campaigns drove these service revenues?")
            suggestions.append("How many customers purchased these services?")
        if has_location:
            suggestions.append("Which providers generate the most revenue at each location?")
        if has_provider:
            suggestions.append("What services do these providers offer most?")
    
    # Marketing ROI drill-downs
    if any(kw in question.lower() for kw in ['campaign', 'marketing', 'roi', 'roas', 'cac']):
        suggestions.append("Which services had the best return from these campaigns?")
        suggestions.append("How do these campaigns perform across different locations?")
        if not has_service:
            suggestions.append("What was the revenue by service for these campaigns?")
    
    # Provider performance drill-downs
    if has_provider:
        if 'top' in question.lower() or 'best' in question.lower():
            suggestions.append("Do these providers have capacity for more appointments?")
            suggestions.append("What customer demographics do these providers serve?")
        elif 'underutilized' in question.lower() or 'low' in question.lower():
            suggestions.append("What high-revenue services could these providers offer?")
            suggestions.append("Are these providers at underperforming locations?")
    
    # Service portfolio drill-downs
    if has_service:
        suggestions.append("Which providers should we train on these services?")
        suggestions.append("What customer segments purchase these services?")
        if not has_location:
            suggestions.append("Which locations should expand these service offerings?")
    
    # Location drill-downs
    if has_location:
        suggestions.append("Which services are underperforming at each location?")
        suggestions.append("How does provider utilization compare across locations?")
    
    # Customer behavior drill-downs
    if any(kw in question.lower() for kw in ['customer', 'patient', 'demographic']):
        suggestions.append("Which services do these customer segments prefer?")
        suggestions.append("What marketing channels reach these customers best?")
    
    return suggestions[:3]


# UI
st.title("🏥 Medspa Business Intelligence")

if not ANTHROPIC_API_KEY:
    st.error("Set ANTHROPIC_API_KEY in .env")
    st.stop()

vectorstore = load_vectorstore()
llm = get_llm()

# Initialize session state
if 'query_history' not in st.session_state:
    st.session_state.query_history = []
if 'current_view_idx' not in st.session_state:
    st.session_state.current_view_idx = -1

# Sidebar
with st.sidebar:
    st.header("📊 Business Analysis Guides")
    
    with st.expander("💰 Growing Revenue"):
        st.markdown("""
**Key Questions:**
- What are my top revenue services?
- Which locations generate the most revenue?
- Which providers are most productive?
- Are there seasonal revenue patterns?

**Strategic Actions:**
- Identify services to promote more heavily
- Allocate staff to high-demand services
- Optimize pricing based on demand
- Plan inventory for seasonal peaks

**Example:** "Show me revenue by service category over the last 6 months"
""")
    
    with st.expander("🎯 Marketing Effectiveness"):
        st.markdown("""
**Key Questions:**
- Which marketing channels give the best ROI?
- What does it cost to acquire a customer?
- Which campaigns drive the most revenue?
- Are certain services better for customer acquisition?

**Strategic Actions:**
- Shift budget to high-ROI channels
- Identify services to feature in campaigns
- Target demographics with proven conversion
- Stop underperforming campaigns

**Example:** "What's the ROI for each marketing campaign?"
""")
    
    with st.expander("👥 Customer Value & Retention"):
        st.markdown("""
**Key Questions:**
- Do customers come back after their first visit?
- Which services lead to repeat business?
- What's the lifetime value of different customer segments?
- Which providers retain customers best?

**Strategic Actions:**
- Promote services that drive repeat visits
- Train staff on retention best practices
- Target high-value customer segments
- Create loyalty programs for valuable services

**Example:** "Show customer return rate by provider and service"
""")
    
    with st.expander("⚡ Operational Efficiency"):
        st.markdown("""
**Key Questions:**
- Are my providers fully utilized?
- Where am I giving unnecessary discounts?
- Which locations are underperforming?
- What's my no-show rate costing me?

**Strategic Actions:**
- Balance workload across providers
- Reduce discount dependency
- Improve underperforming locations
- Implement no-show policies

**Example:** "Show provider utilization and revenue per hour by location"
""")
    
    with st.expander("📈 Service Portfolio Optimization"):
        st.markdown("""
**Key Questions:**
- Which services should I expand?
- What services aren't profitable?
- Do certain services work well together?
- Should I add new service categories?

**Strategic Actions:**
- Expand high-margin services
- Cross-sell complementary services
- Consider discontinuing low performers
- Train staff on profitable services

**Example:** "Compare profit margins across service categories"
""")
    
    st.divider()
    st.header("💡 Start Here - Common Questions")
    
    examples = {
        "Revenue Growth": [
            "What are my top 10 revenue-generating services?",
            "Show monthly revenue trends by location",
            "Which providers generated the most revenue last quarter?"
        ],
        "Marketing ROI": [
            "What's the return on investment for each marketing campaign?",
            "Which marketing channels have the lowest customer acquisition cost?",
            "Show revenue by campaign and service"
        ],
        "Customer Insights": [
            "What's the average customer lifetime value by age group?",
            "Which services have the highest customer return rate?",
            "Show customer demographics for my top services"
        ],
        "Operations": [
            "Which providers are underutilized?",
            "What's my no-show rate by location?",
            "How much revenue am I losing to discounts?"
        ],
        "Service Portfolio": [
            "Which service categories generate the most revenue?",
            "What services do high-value customers purchase?",
            "Show service adoption rates by location"
        ]
    }
    
    for category, questions in examples.items():
        st.subheader(category)
        for q in questions:
            if st.button(q, key=q, use_container_width=True):
                st.session_state.selected_question = q
                st.rerun()

# Query history navigation
if len(st.session_state.query_history) > 0:
    st.subheader("📜 Analysis History")
    col1, col2, col3 = st.columns([3, 1, 1])
    
    with col1:
        history_options = [f"{i+1}. {h['question'][:60]}..." if len(h['question']) > 60 else f"{i+1}. {h['question']}" 
                          for i, h in enumerate(st.session_state.query_history)]
        selected_history = st.selectbox("Previous analyses:", history_options, 
                                       index=st.session_state.current_view_idx if st.session_state.current_view_idx >= 0 else 0)
        selected_idx = history_options.index(selected_history)
    
    with col2:
        if st.button("🔄 Load", type="primary"):
            st.session_state.current_view_idx = selected_idx
            st.rerun()
    
    with col3:
        if st.button("🗑️ Clear All"):
            st.session_state.query_history = []
            st.session_state.current_view_idx = -1
            st.rerun()

# Main input
question = st.text_input("Ask a business question:", 
                         value=st.session_state.get('selected_question', ''),
                         placeholder="What are my top revenue services?")

# Show cached result
if st.session_state.current_view_idx >= 0 and st.session_state.current_view_idx < len(st.session_state.query_history):
    cached = st.session_state.query_history[st.session_state.current_view_idx]
    
    st.info(f"📌 Viewing saved analysis #{st.session_state.current_view_idx + 1}")
    st.markdown(f"**Question:** {cached['question']}")
    
    with st.expander("View Technical Query"):
        st.json(cached['query'])
    
    col1, col2 = st.columns([2, 1])
    
    with col1:
        st.subheader("📊 Visualization")
        if cached.get('fig'):
            st.plotly_chart(cached['fig'], use_container_width=True)
        else:
            st.dataframe(cached['df'], use_container_width=True)
    
    with col2:
        st.subheader("📋 Data")
        st.dataframe(cached['df'], height=400)
        st.metric("Total Rows", len(cached['df']))
    
    st.subheader("💡 Business Analysis")
    st.markdown(cached['analysis'])
    
    # Follow-ups
    suggestions = suggest_followups(cached['question'], cached['df'])
    if suggestions:
        st.subheader("🔍 Dig Deeper")
        for idx, sugg in enumerate(suggestions):
            if st.button(sugg, key=f"cached_drill_{idx}"):
                st.session_state.selected_question = sugg
                st.session_state.current_view_idx = -1
                st.rerun()

# Execute new query
elif question:
    with st.spinner("Analyzing your business data..."):
        try:
            cube_query = generate_cube_query(question, vectorstore, llm)
            
            with st.expander("View Technical Query"):
                st.json(cube_query)
            
            df = query_cube(cube_query)
            
            if df.empty:
                st.warning("No results found. Try rephrasing your question or adjusting filters.")
            else:
                col1, col2 = st.columns([2, 1])
                
                with col1:
                    st.subheader("📊 Visualization")
                    fig = create_chart(df, question)
                    if fig:
                        st.plotly_chart(fig, use_container_width=True)
                    else:
                        st.dataframe(df, use_container_width=True)
                
                with col2:
                    st.subheader("📋 Data")
                    st.dataframe(df, height=400)
                    st.metric("Total Rows", len(df))
                
                st.subheader("💡 Business Analysis")
                with st.spinner("Generating insights..."):
                    analysis = generate_insights(question, df, cube_query, llm)
                    st.markdown(analysis)
                
                # Follow-ups
                suggestions = suggest_followups(question, df)
                if suggestions:
                    st.subheader("🔍 Dig Deeper")
                    for idx, sugg in enumerate(suggestions):
                        if st.button(sugg, key=f"drill_{idx}"):
                            st.session_state.selected_question = sugg
                            st.session_state.current_view_idx = -1
                            st.rerun()
                
                # Cache
                st.session_state.query_history.insert(0, {
                    'question': question,
                    'query': cube_query,
                    'df': df,
                    'fig': fig,
                    'analysis': analysis
                })
                
                if len(st.session_state.query_history) > 10:
                    st.session_state.query_history = st.session_state.query_history[:10]
                
        except Exception as e:
            st.error(f"Error: {e}")
            with st.expander("View Details"):
                import traceback
                st.code(traceback.format_exc())