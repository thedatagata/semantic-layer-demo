Medspa Analytics - Self-Service BI Platform
Natural language business intelligence for medspa operators. Ask questions, get insights.
Quick Setup
Prerequisites

AWS account with admin access
Docker Desktop installed
Python 3.11+
Anthropic API key (console.anthropic.com)

1. Clone & Configure
bashgit clone <repo-url>
cd medspa-analytics
cp .env.example .env
Edit .env:
AWS_REGION=us-east-1
REDSHIFT_MASTER_PASSWORD=YourSecurePassword123!
ANTHROPIC_API_KEY=sk-ant-...
2. Run Setup Script
bashchmod +x setup.sh
./setup.sh
This installs:

uv (Python package manager)
AWS CLI (if needed)
All Python dependencies
Node.js & Cube
AWS infrastructure (S3, Redshift, IAM)
Mock data (10K appointments)

Takes ~15 minutes. Grab coffee.
3. Start Services
bash./start.sh
Opens:

Cube: http://localhost:4000
Streamlit: http://localhost:8501

4. Ask Questions
Try: "What are my top revenue services?"
Architecture

Redshift: Data warehouse
Cube: Semantic layer (YAML configs)
LangChain + Claude: NL query translation
Streamlit: UI

Cost
~$200-300/month (mostly Redshift). Pause cluster when not in use.
Troubleshooting

Cube won't connect: Check security group allows port 5439
No vector store: Delete chroma_db/, restart Streamlit
Query timeouts: Add date filters to questions

Files

*.yml: Cube semantic models
langchain_cube_streamlit.py: Main app
generate_data.py: Synthetic data generator