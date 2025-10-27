"""
Natural language → Cube SQL → Metabase viz + Analysis
"""
import os
import json
import requests
from pathlib import Path
from langchain_anthropic import ChatAnthropic
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

CUBE_API_URL = "http://localhost:4000"
METABASE_URL = "http://localhost:3000"
METABASE_USER = os.getenv("METABASE_USER")
METABASE_PASSWORD = os.getenv("METABASE_PASSWORD")
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY")


class MetabaseClient:
    def __init__(self, url, email, password):
        self.url = url
        self.session_token = self._authenticate(email, password)
        self.database_id = self._get_cube_database_id()
    
    def _authenticate(self, email, password):
        response = requests.post(f"{self.url}/api/session", json={"username": email, "password": password})
        response.raise_for_status()
        return response.json()["id"]
    
    def _get_headers(self):
        return {"X-Metabase-Session": self.session_token}
    
    def _get_cube_database_id(self):
        response = requests.get(f"{self.url}/api/database", headers=self._get_headers())
        response.raise_for_status()
        for db in response.json()["data"]:
            if "cube" in db["name"].lower():
                return db["id"]
        raise Exception("Cube database not found")
    
    def create_question(self, question_text, sql, viz_type="bar"):
        card_data = {
            "name": question_text[:100],
            "dataset_query": {
                "database": self.database_id,
                "type": "native",
                "native": {"query": sql}
            },
            "display": viz_type,
            "visualization_settings": {}
        }
        
        response = requests.post(f"{self.url}/api/card", headers=self._get_headers(), json=card_data)
        
        if not response.ok:
            error_detail = response.text
            try:
                error_json = response.json()
                error_detail = json.dumps(error_json, indent=2)
            except:
                pass
            raise Exception(f"Metabase error creating card:\n{error_detail}\n\nSQL:\n{sql}")
        
        card_id = response.json()["id"]
        
        result_response = requests.post(f"{self.url}/api/card/{card_id}/query", headers=self._get_headers())
        result_response.raise_for_status()
        
        return {
            "url": f"{self.url}/question/{card_id}",
            "results": result_response.json()
        }


def load_cube_metadata():
    """Load Cube metadata into vector store"""
    response = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta")
    response.raise_for_status()
    meta = response.json()
    
    documents = []
    
    for cube in meta.get('cubes', []):
        cube_name = cube['name']
        cube_title = cube.get('title', cube_name)
        
        # Add measures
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
        
        # Add dimensions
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
    vectorstore = FAISS.from_documents(documents=documents, embedding=embeddings)
    vectorstore.save_local("vectorstore.pkl")
    
    return vectorstore


def generate_sql(question: str, vectorstore, llm) -> str:
    """Generate SQL from natural language using Cube metadata"""
    
    # Search for relevant columns
    column_docs = vectorstore.similarity_search(question, k=20)
    
    # Group by table
    columns_by_table = {}
    for doc in column_docs:
        if doc.metadata.get('column_member_type'):
            table = doc.metadata.get('table_name', '')
            col_name = doc.metadata.get('column_name', '')
            col_title = doc.metadata.get('column_title', '')
            member_type = doc.metadata.get('column_member_type', '')
            
            if table not in columns_by_table:
                columns_by_table[table] = []
            
            columns_by_table[table].append(f"{col_title} [{col_name}] ({member_type})")
    
    # Format context
    context_parts = []
    for table, columns in columns_by_table.items():
        context_parts.append(f"{table}:\n  " + "\n  ".join(columns))
    
    columns_context = "\n\n".join(context_parts)
    
    # Generate SQL
    prompt = f"""Generate SQL for Cube semantic layer.

Question: "{question}"

Available fields from Cube:
{columns_context}

CRITICAL RULES:
1. Use field names EXACTLY as shown in brackets [like.this]
2. NO JOINs - all relationships pre-defined in Cube
3. GROUP BY all non-aggregated columns
4. Use appointments table for analysis queries

Examples:
- SELECT appointments.location_name, appointments.total_revenue FROM appointments GROUP BY 1
- SELECT appointments.service_category, appointments.count FROM appointments GROUP BY 1

Return ONLY the SQL query, no explanation or markdown:"""
    
    response = llm.invoke(prompt)
    sql = response.content.strip()
    
    # Clean markdown
    if sql.startswith('```'):
        sql = sql.replace('```sql', '').replace('```', '').strip()
    
    return sql


def generate_analysis(question: str, sql: str, query_results: dict, llm) -> str:
    """Generate business insights from query results"""
    
    data = query_results.get('data', {})
    rows = data.get('rows', [])
    columns = data.get('cols', [])
    
    if not rows:
        return "No data returned from query."
    
    # Format top rows for analysis
    sample_rows = rows[:25]
    col_names = [c.get('display_name', c.get('name', '')) for c in columns]
    
    formatted_data = []
    for row in sample_rows:
        formatted_data.append(dict(zip(col_names, row)))
    
    prompt = f"""Analyze this medspa data.

Question: {question}
SQL: {sql}

Results ({len(sample_rows)} of {len(rows)} rows):
{json.dumps(formatted_data, indent=2, default=str)}

Provide:
1. KEY FINDING: What stands out (specific numbers)
2. BUSINESS IMPLICATION: What this means
3. RECOMMENDATION: Specific action to take

Be direct and actionable."""
    
    response = llm.invoke(prompt)
    return response.content.strip()


def determine_viz_type(question: str, sql: str) -> str:
    """Determine visualization type"""
    sql_lower = sql.lower()
    
    if any(word in sql_lower for word in ['appointment_date', 'cohort_month', 'date_trunc']):
        return 'line'
    if 'limit' in sql_lower and 'order by' in sql_lower:
        return 'bar'
    if 'count(' in sql_lower and 'group by' not in sql_lower:
        return 'scalar'
    
    return 'bar' if 'group by' in sql_lower else 'table'


def main():
    if not all([METABASE_USER, METABASE_PASSWORD, ANTHROPIC_API_KEY]):
        print("❌ Set METABASE_USER, METABASE_PASSWORD, ANTHROPIC_API_KEY")
        return
    
    print("Initializing...")
    
    # Load or create vector store
    if not Path("vectorstore.pkl").exists():
        print("Building vector store from Cube metadata...")
        vectorstore = load_cube_metadata()
    else:
        print("Loading vector store...")
        embeddings = HuggingFaceEmbeddings(model_name="sentence-transformers/all-MiniLM-L6-v2")
        vectorstore = FAISS.load_local("vectorstore.pkl", embeddings, allow_dangerous_deserialization=True)
    
    metabase = MetabaseClient(METABASE_URL, METABASE_USER, METABASE_PASSWORD)
    llm = ChatAnthropic(model="claude-sonnet-4-5-20250929", temperature=0, api_key=ANTHROPIC_API_KEY)
    
    print(f"✓ Ready (DB: {metabase.database_id})\n")
    print("="*60)
    print("Natural Language → Cube SQL → Visualization + Analysis")
    print("Commands: 'quit', 'reload' (rebuild from Cube)")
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
            
            # Generate SQL from Cube metadata
            print("\nGenerating SQL from Cube metadata...")
            sql = generate_sql(question, vectorstore, llm)
            print(f"\nSQL:\n{sql}\n")
            
            # Create visualization
            print("Creating visualization...")
            viz_type = determine_viz_type(question, sql)
            result = metabase.create_question(question, sql, viz_type)
            
            row_count = len(result['results'].get('data', {}).get('rows', []))
            print(f"✓ {row_count} rows")
            print(f"📊 {result['url']}")
            
            # Generate analysis
            print("\nGenerating analysis...")
            analysis = generate_analysis(question, sql, result['results'], llm)
            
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