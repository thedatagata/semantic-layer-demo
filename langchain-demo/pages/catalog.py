"""
Semantic Catalog - Views & Data Model Documentation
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

def create_views_diagram(views, cubes):
    """Generate views architecture diagram"""
    dot = graphviz.Digraph()
    dot.attr(rankdir='TB')
    
    # Views layer (top)
    with dot.subgraph(name='cluster_views') as v:
        v.attr(label='Views (Semantic Layer)', style='filled', fillcolor='lightblue')
        for view in views:
            v.node(view['name'], view['name'], shape='box', style='filled', fillcolor='#4ECDC4')
    
    # Cubes layer (bottom)
    with dot.subgraph(name='cluster_cubes') as c:
        c.attr(label='Cubes (Data Model)', style='filled', fillcolor='lightgray')
        fact = next((cube for cube in cubes if cube['name'] == 'appointments'), None)
        if fact:
            c.node(fact['name'], fact['name'], shape='box', style='filled', fillcolor='#FF6B6B')
        for cube in cubes:
            if cube['name'] != 'appointments' and cube['name'] not in [v['name'] for v in views]:
                c.node(cube['name'], cube['name'], shape='box', style='filled', fillcolor='lightgray')
    
    return dot

meta = get_metadata()
all_items = meta.get('cubes', [])

# Known view names
view_names = {'service_performance', 'provider_performance', 'campaign_roi',
              'patient_analytics', 'location_performance', 'repeat_bookings'}

views = [item for item in all_items if item['name'] in view_names]
cubes = [item for item in all_items if item['name'] not in view_names]

st.title("📊 Semantic Catalog")

# Architecture diagram
st.subheader("Architecture Overview")
diagram = create_views_diagram(views, cubes)
st.graphviz_chart(diagram)

st.markdown("""
**Views** (blue) - Pre-built data products for specific analyses  
**Appointments** (red) - Fact table with all measures  
**Other cubes** (gray) - Dimension tables
""")

st.divider()

# View explorer
st.subheader("Explore Views")

selected_view = st.selectbox("Select view:", [v['name'] for v in views])
view = next(v for v in views if v['name'] == selected_view)

# View description
if view.get('description'):
    st.info(view['description'])

col1, col2 = st.columns(2)

with col1:
    st.markdown("### 📈 Measures")
    measures = view.get('measures', [])
    if measures:
        for m in measures:
            with st.expander(f"**{m['name']}** • `{m['type']}`"):
                if m.get('title'):
                    st.markdown(f"**{m['title']}**")
                if m.get('description'):
                    st.info(m['description'])
    else:
        st.caption("No measures defined at view level")

with col2:
    st.markdown("### 🏷️ Dimensions")
    dimensions = view.get('dimensions', [])
    if dimensions:
        for d in dimensions:
            pk = " 🔑" if d.get('primaryKey') else ""
            with st.expander(f"**{d['name']}** • `{d['type']}`{pk}"):
                if d.get('title'):
                    st.markdown(f"**{d['title']}**")
                if d.get('description'):
                    st.info(d['description'])
    else:
        st.caption("All dimensions inherited from cubes")

st.divider()

# Cube explorer
st.subheader("Explore Cubes (Data Model)")

selected_cube = st.selectbox("Select cube:", [c['name'] for c in cubes])
cube = next(c for c in cubes if c['name'] == selected_cube)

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
    st.markdown("### 🔖 Dimensions")
    for d in cube.get('dimensions', []):
        pk = " 🔑" if d.get('primaryKey') else ""
        with st.expander(f"**{d['name']}** • `{d['type']}`{pk}"):
            if d.get('title'):
                st.markdown(f"**{d['title']}**")
            if d.get('description'):
                st.info(d['description'])
            if d.get('sql'):
                st.code(d['sql'], language='sql')