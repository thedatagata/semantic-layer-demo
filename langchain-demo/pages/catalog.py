"""
Semantic Catalog - Star Schema & Cube Documentation
"""
import os
import requests
import streamlit as st
import graphviz

CUBE_API_URL = os.getenv("CUBE_API_URL", "http://localhost:4000")

st.set_page_config(page_title="Semantic Catalog", layout="wide")

@st.cache_data(ttl=300)
def get_metadata():
    response = requests.get(f"{CUBE_API_URL}/cubejs-api/v1/meta")
    return response.json()

def create_star_schema(fact_cube, dim_cubes):
    """Generate star schema diagram"""
    dot = graphviz.Digraph()
    dot.attr(rankdir='TB')
    
    # Fact table (center, large)
    dot.node('fact', fact_cube['name'], 
             shape='box', style='filled', fillcolor='#FF6B6B', 
             fontsize='16', width='2', height='1')
    
    # Dimension tables (around fact)
    for dim in dim_cubes:
        dot.node(dim['name'], dim['name'],
                shape='box', style='filled', fillcolor='#4ECDC4',
                fontsize='12')
        dot.edge('fact', dim['name'], dir='none', style='dashed')
    
    return dot

meta = get_metadata()
cubes = meta.get('cubes', [])

# Identify fact and dimension tables
fact_table = next((c for c in cubes if c['name'] == 'appointments'), cubes[0])
dim_tables = [c for c in cubes if len(c.get('joins', [])) == 0 and c['name'] != fact_table['name']]

st.title("📊 Semantic Catalog")

# Star Schema
st.subheader("Star Schema")
star = create_star_schema(fact_table, dim_tables)
st.graphviz_chart(star)

# Fixed line 52 - use double quotes for f-string, single quotes for dict keys
dim_names = ", ".join([f"`{d['name']}`" for d in dim_tables])
st.markdown(f"**Fact Table:** `{fact_table['name']}` (red) | **Dimensions:** {dim_names} (teal)")

st.divider()

# Cube Explorer
st.subheader("Explore Cubes")

selected = st.selectbox("Select cube:", [c['name'] for c in cubes])
cube = next(c for c in cubes if c['name'] == selected)

col1, col2 = st.columns(2)

with col1:
    st.markdown("### 📏 Measures")
    for m in cube.get('measures', []):
        with st.expander(f"**{m['name']}** • `{m['type']}`"):
            if m.get('title'):
                st.markdown(f"**{m['title']}**")
            if m.get('description'):
                st.info(m['description'])
            if m.get('sql'):
                st.code(m['sql'], language='sql')

with col2:
    st.markdown("### 📐 Dimensions")
    for d in cube.get('dimensions', []):
        pk = " 🔑" if d.get('primaryKey') else ""
        with st.expander(f"**{d['name']}** • `{d['type']}`{pk}"):
            if d.get('title'):
                st.markdown(f"**{d['title']}**")
            if d.get('description'):
                st.info(d['description'])
            if d.get('sql'):
                st.code(d['sql'], language='sql')