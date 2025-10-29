"""
Medspa Business Intelligence - Owner Dashboard (Views-Powered)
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

# View definitions for routing
VIEW_PATTERNS = {
    'service_performance': [
        'service', 'revenue by service', 'profitable service', 'service category',
        'service revenue', 'service performance', 'cac', 'customer acquisition cost'
    ],
    'provider_performance': [
        'provider', 'underutilized', 'revenue per hour', 'provider capacity',
        'provider efficiency', 'staff', 'utilization'
    ],
    'campaign_roi': [
        'campaign', 'marketing', 'roas', 'roi', 'ad spend', 'marketing channel',
        'marketing budget', 'cost per acquisition'
    ],
    'patient_analytics': [
        'patient', 'customer', 'clv', 'lifetime value', 'demographic',
        'age group', 'gender', 'referral', 'retention'
    ],
    'location_performance': [
        'location', 'city', 'office', 'branch', 'geographic'
    ],
    'repeat_bookings': [
        'repeat', 'return', 'comeback', 'retention rate', 'loyal',
        'visits per patient', 'repeat customer'
    ]
}


@st.cache_resource
def load_vectorstore():
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    
    if Path("./chroma_db").exists():
        return Chroma(persist_directory="./chroma_db", embedding_function=embeddings)
    
    response = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta")
    meta = response.json()
    
    # Known view names
    view_names = {'service_performance', 'provider_performance', 'campaign_roi',
                  'patient_analytics', 'location_performance', 'repeat_bookings'}
    
    documents = []
    
    for cube in meta.get('cubes', []):
        # Only index views, not cubes
        if cube['name'] not in view_names:
            continue
        
        # Add view description
        documents.append(Document(
            page_content=f"{cube.get('title', cube['name'])} - {cube.get('description', '')}",
            metadata={
                'view_name': cube['name'],
                'type': 'view_description'
            }
        ))
        
        # Add measures
        for measure in cube.get('measures', []):
            documents.append(Document(
                page_content=f"{measure.get('title', measure['name'])} {measure.get('description', '')}",
                metadata={
                    'view_name': cube['name'],
                    'member_name': measure['name'],
                    'member_type': 'measure'
                }
            ))
        
        # Add dimensions
        for dimension in cube.get('dimensions', []):
            documents.append(Document(
                page_content=f"{dimension.get('title', dimension['name'])} {dimension.get('description', '')}",
                metadata={
                    'view_name': cube['name'],
                    'member_name': dimension['name'],
                    'member_type': 'dimension'
                }
            ))
    
    vectorstore = Chroma.from_documents(documents=documents, embedding=embeddings, persist_directory="./chroma_db")
    return vectorstore


@st.cache_resource
def get_llm():
    return ChatAnthropic(model="claude-sonnet-4-5-20250929", temperature=0, api_key=ANTHROPIC_API_KEY)


def identify_view(question: str, vectorstore) -> str:
    """Identify which view to use based on question"""
    # First try pattern matching
    question_lower = question.lower()
    for view_name, patterns in VIEW_PATTERNS.items():
        if any(pattern in question_lower for pattern in patterns):
            return view_name
    
    # Fall back to semantic search on view descriptions
    view_docs = vectorstore.similarity_search(
        question, 
        k=1, 
        filter={'type': 'view_description'}
    )
    
    if view_docs:
        return view_docs[0].metadata['view_name']
    
    # Default to service_performance
    return 'service_performance'


def generate_cube_query(question: str, vectorstore, llm) -> dict:
    """Generate Cube query using views"""
    
    # Identify which view to use
    view_name = identify_view(question, vectorstore)
    
    # Get relevant members from that view
    member_docs = vectorstore.similarity_search(
        question,
        k=25,
        filter={'view_name': view_name}
    )
    
    measures = [doc.metadata['member_name'] for doc in member_docs 
                if doc.metadata.get('member_type') == 'measure'][:12]
    dimensions = [doc.metadata['member_name'] for doc in member_docs 
                  if doc.metadata.get('member_type') == 'dimension'][:12]
    
    # View-specific guidance
    view_guidance = {
        'service_performance': """
- For revenue: use appointments_total_revenue, appointments_revenue_per_appointment
- For volume: use appointments_count, appointments_unique_patients
- For CAC/marketing: include campaigns_campaign_name, campaigns_total_budget
- Group by: service_name, service_category, service_price_tier""",
        
        'provider_performance': """
- For capacity: use appointments_provider_utilization_hours, appointments_revenue_per_provider_hour
- For volume: use appointments_count, appointments_unique_patients
- Group by: provider_name, provider_role, services_category""",
        
        'campaign_roi': """
- For ROI: use roi_percentage, roas, cost_per_acquisition (calculated in view)
- For revenue: use appointments_total_revenue, campaigns_total_budget
- Group by: campaign_name, channel, channel_group""",
        
        'patient_analytics': """
- For CLV: use appointments_avg_patient_clv if available, otherwise appointments_total_revenue / appointments_unique_patients
- For behavior: use appointments_count, appointments_unique_services
- Group by: age_group, gender, referral_channel""",
        
        'location_performance': """
- For performance: use appointments_total_revenue, appointments_count
- For capacity: use appointments_provider_utilization_hours
- Group by: location_name, city, state""",
        
        'repeat_bookings': """
- ALWAYS include both count AND unique_patients
- Calculate repeat rate: count / unique_patients
- Group by: services_service_name, providers_provider_name, patients_age_group"""
    }
    
    prompt = f"""Generate Cube JSON query for: "{question}"

VIEW: {view_name}
AVAILABLE MEASURES: {", ".join(measures)}
AVAILABLE DIMENSIONS: {", ".join(dimensions)}

VIEW-SPECIFIC GUIDANCE:
{view_guidance.get(view_name, '')}

RULES:
- Member names are prefixed (e.g., "appointments_count", "services_service_name")
- Use exact member names from AVAILABLE lists
- Add order: [{{"id": "measure_name", "desc": true}}] for rankings
- Add limit: 20 for top-N queries
- For time trends, include time dimension with dateRange filter

Return ONLY valid JSON:
{{
  "measures": ["view.measure1"],
  "dimensions": ["view.dimension1"],
  "order": {{
    "measure1": "desc"
  }},
  "limit": 20
}}"""
    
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
    
    if 'revenue' in question.lower():
        if has_service:
            suggestions.append("Which marketing campaigns drove these service revenues?")
        if has_provider:
            suggestions.append("Which providers generate the most revenue at each location?")
    
    if any(kw in question.lower() for kw in ['campaign', 'marketing', 'roi']):
        suggestions.append("Which services had the best return from these campaigns?")
        suggestions.append("How do these campaigns perform across different locations?")
    
    if has_provider:
        if 'top' in question.lower() or 'best' in question.lower():
            suggestions.append("Do these providers have capacity for more appointments?")
        elif 'underutilized' in question.lower():
            suggestions.append("What high-revenue services could these providers offer?")
    
    if has_service:
        suggestions.append("Which providers should we train on these services?")
    
    return suggestions[:3]


# UI - Keep existing layout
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

# Sidebar - Keep existing sidebar structure
with st.sidebar:
    st.header("📊 Business Analysis Guides")
    
    with st.expander("💰 Growing Revenue"):
        st.markdown("""
**Key Questions:**
- What are my top revenue services?
- Which locations generate the most revenue?
- Which providers are most productive?

**Example:** "Show me revenue by service category over the last 6 months"
""")
    
    with st.expander("🎯 Marketing Effectiveness"):
        st.markdown("""
**Key Questions:**
- Which marketing channels give the best ROI?
- What does it cost to acquire a customer?
- Which campaigns drive the most revenue?

**Example:** "What's the ROI for each marketing campaign?"
""")
    
    with st.expander("💥 Customer Value & Retention"):
        st.markdown("""
**Key Questions:**
- Do customers come back after their first visit?
- Which services lead to repeat business?
- What's the lifetime value of different customer segments?

**Example:** "Show customer return rate by provider and service"
""")
    
    with st.expander("⚡ Operational Efficiency"):
        st.markdown("""
**Key Questions:**
- Are my providers fully utilized?
- Where am I giving unnecessary discounts?
- What's my no-show rate costing me?

**Example:** "Show provider utilization and revenue per hour by location"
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
            "Which services have the highest customer return rate?",
            "Show customer demographics for my top services"
        ],
        "Operations": [
            "Which providers are underutilized?",
            "What's my no-show rate by location?"
        ]
    }
    
    for category, questions in examples.items():
        st.subheader(category)
        for q in questions:
            if st.button(q, key=q, use_container_width=True):
                st.session_state.selected_question = q
                st.rerun()

# Query history navigation - Keep existing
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

# Show cached result - Keep existing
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
    
    suggestions = suggest_followups(cached['question'], cached['df'])
    if suggestions:
        st.subheader("🔍 Dig Deeper")
        for idx, sugg in enumerate(suggestions):
            if st.button(sugg, key=f"cached_drill_{idx}"):
                st.session_state.selected_question = sugg
                st.session_state.current_view_idx = -1
                st.rerun()

# Execute new query - Keep existing structure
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