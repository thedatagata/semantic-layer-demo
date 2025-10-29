"""
Natural language → Cube REST API → Plotly visualization + Analysis
"""
import os
import json
import requests
import pandas as pd
import plotly.express as px
from pathlib import Path
from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
from langchain_core.documents import Document

load_dotenv()

CUBE_API_URL = os.getenv("CUBE_API_URL", "http://localhost:4000")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")


def load_cube_metadata():
    """Load Cube metadata into vector store"""
    response = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta")
    response.raise_for_status()
    meta = response.json()
    
    documents = []
    
    for cube in meta.get('cubes', []):
        cube_name = cube['name']
        
        for measure in cube.get('measures', []):
            content = f"Measure: {measure.get('title', measure['name'])}\nFull name: {measure['name']}\nType: {measure.get('type', 'unknown')}"
            documents.append(Document(
                page_content=content,
                metadata={
                    'table_name': cube_name,
                    'column_name': measure['name'],
                    'column_title': measure.get('title', measure['name']),
                    'column_member_type': 'measure'
                }
            ))
        
        for dimension in cube.get('dimensions', []):
            content = f"Dimension: {dimension.get('title', dimension['name'])}\nFull name: {dimension['name']}"
            documents.append(Document(
                page_content=content,
                metadata={
                    'table_name': cube_name,
                    'column_name': dimension['name'],
                    'column_title': dimension.get('title', dimension['name']),
                    'column_member_type': 'dimension'
                }
            ))
    
    print(f"✓ Loaded {len(documents)} fields from Cube")
    
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    vectorstore = Chroma.from_documents(
        documents=documents,
        embedding=embeddings,
        persist_directory="./chroma_db"
    )
    
    return vectorstore


def generate_cube_query(question: str, vectorstore, llm) -> dict:
    """Generate Cube JSON query from natural language"""
    
    column_docs = vectorstore.similarity_search(question, k=20)
    
    measures_list = []
    dimensions_list = []
    
    for doc in column_docs:
        member_type = doc.metadata.get('column_member_type')
        col_name = doc.metadata.get('column_name')
        
        if member_type == 'measure':
            measures_list.append(col_name)
        elif member_type == 'dimension':
            dimensions_list.append(col_name)
    
    measures_str = "\n  ".join(measures_list[:10])
    dimensions_str = "\n  ".join(dimensions_list[:10])
    
    prompt = f"""Generate a Cube JSON query.

Question: "{question}"

Available MEASURES (use in "measures" array):
  {measures_str}

Available DIMENSIONS (use in "dimensions" array):
  {dimensions_str}

CRITICAL RULES:
1. For revenue/performance queries, ALWAYS use appointments cube
2. Measures go in "measures" array ONLY
3. Dimensions go in "dimensions" array ONLY
4. NEVER use subquery dimensions (providers.total_revenue, locations.total_revenue, etc.)
5. Use "order" for sorting, "limit" to restrict rows

CUBE PREFERENCE:
- Revenue queries → appointments.total_revenue + appointments.provider_name
- Performance queries → appointments cube
- Retention → patient_retention cube
- Active users → active_patients cube

CORRECT EXAMPLES:
{{
  "measures": ["appointments.total_revenue"],
  "dimensions": ["appointments.provider_name"],
  "order": {{"appointments.total_revenue": "desc"}},
  "limit": 10
}}

{{
  "measures": ["appointments.total_revenue", "appointments.count"],
  "dimensions": ["appointments.location_name", "appointments.service_category"]
}}

Return ONLY valid JSON:"""
    
    response = llm.invoke(prompt)
    query_str = response.content.strip()
    
    if query_str.startswith('```'):
        query_str = query_str.replace('```json', '').replace('```', '').strip()
    
    return json.loads(query_str)


def query_cube(cube_query: dict, max_retries: int = 5) -> pd.DataFrame:
    """Execute query against Cube and return DataFrame"""
    for attempt in range(max_retries):
        response = requests.post(
            f"{CUBE_API_URL}/cubejs-api/v1/load",
            json={"query": cube_query}
        )
        response.raise_for_status()
        result = response.json()
        
        # Handle "Continue wait" - retry the query
        if 'error' in result and result['error'] == 'Continue wait':
            if attempt < max_retries - 1:
                print(f"  Query in progress, retrying ({attempt + 1}/{max_retries})...")
                continue
            else:
                raise Exception("Query timeout - try simplifying the question or add pre-aggregations")
        
        # Check for other errors
        if 'error' in result:
            raise Exception(f"Cube error: {result['error']}")
        
        # Get data from results
        if 'data' in result:
            data = result['data']
        elif 'results' in result and len(result['results']) > 0:
            data = result['results'][0]['data']
        else:
            raise Exception(f"Unexpected response format: {result}")
        
        return pd.DataFrame(data)
    
    raise Exception("Max retries exceeded")


def create_visualization(df: pd.DataFrame, question: str):
    """Create Plotly visualization and save as HTML"""
    if df.empty:
        print("No data to visualize")
        return None
    
    # Determine chart type
    columns = df.columns.tolist()
    
    # Check for time series
    time_cols = [c for c in columns if 'date' in c.lower() or 'time' in c.lower()]
    numeric_cols = df.select_dtypes(include=['number']).columns.tolist()
    categorical_cols = df.select_dtypes(include=['object']).columns.tolist()
    
    if time_cols and numeric_cols:
        # Line chart for time series
        fig = px.line(df, x=time_cols[0], y=numeric_cols[0], 
                     title=question)
    elif len(categorical_cols) >= 1 and len(numeric_cols) >= 1:
        # Bar chart
        fig = px.bar(df, x=categorical_cols[0], y=numeric_cols[0],
                    title=question)
    elif len(numeric_cols) >= 2:
        # Scatter
        fig = px.scatter(df, x=numeric_cols[0], y=numeric_cols[1],
                        title=question)
    else:
        # Table fallback
        return df
    
    # Save to HTML file
    output_file = "chart.html"
    fig.write_html(output_file)
    print(f"📊 Chart saved to: {output_file}")
    print(f"   Open in Windows: file://{os.path.abspath(output_file)}")
    
    return fig


def generate_analysis(question: str, query: dict, df: pd.DataFrame, llm) -> str:
    """Generate business insights"""
    
    if df.empty:
        return "No data returned from query."
    
    sample_data = df.head(25).to_dict('records')
    
    prompt = f"""Analyze this medspa data.

Question: {question}
Query: {json.dumps(query, indent=2)}

Results ({len(sample_data)} of {len(df)} rows):
{json.dumps(sample_data, indent=2, default=str)}

Provide:
1. KEY FINDING: What stands out (specific numbers)
2. BUSINESS IMPLICATION: What this means
3. RECOMMENDATION: Specific action to take

Be direct and actionable."""
    
    response = llm.invoke(prompt)
    return response.content.strip()


def main():
    if not ANTHROPIC_API_KEY:
        print("❌ ANTHROPIC_API_KEY not set")
        return
    
    print("Initializing...")
    
    embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
    
    # Load or create ChromaDB
    if Path("./chroma_db").exists():
        print("Loading vector store...")
        vectorstore = Chroma(
            persist_directory="./chroma_db",
            embedding_function=embeddings
        )
    else:
        print("Building vector store from Cube metadata...")
        vectorstore = load_cube_metadata()
    
    llm = ChatAnthropic(model="claude-sonnet-4-5-20250929", temperature=0, api_key=ANTHROPIC_API_KEY)
    
    print("✓ Ready\n")
    print("="*60)
    print("Natural Language → Cube → Plotly Visualization + Analysis")
    print("Commands: 'quit', 'reload'")
    print("="*60)
    
    while True:
        question = input("\nQuestion: ").strip()
        
        if question.lower() == 'quit':
            break
        
        if question.lower() == 'reload':
            vectorstore = load_cube_metadata()
            continue
        
        if not question:
            continue
        
        try:
            print("\n" + "="*60)
            print(f"Processing: {question}")
            print("="*60)
            
            # Generate and execute query
            print("\nGenerating Cube query...")
            cube_query = generate_cube_query(question, vectorstore, llm)
            print(f"\nQuery:\n{json.dumps(cube_query, indent=2)}\n")
            
            print("Querying Cube...")
            df = query_cube(cube_query)
            print(f"✓ {len(df)} rows returned")
            
            # Visualize
            print("\nCreating visualization...")
            create_visualization(df, question)
            
            # Show data in terminal
            print("\nData Preview:")
            print(df.to_string(index=False))
            print(f"\nTotal rows: {len(df)}")
            
            # Analyze
            print("\nGenerating analysis...")
            analysis = generate_analysis(question, cube_query, df, llm)
            
            print("\n" + "="*60)
            print("ANALYSIS")
            print("="*60)
            print(analysis)
            print("="*60)
            
        except Exception as e:
            print(f"\n❌ Error: {e}")
            import traceback
            traceback.print_exc()


if __name__ == "__main__":
    main()