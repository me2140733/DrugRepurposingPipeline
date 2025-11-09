#!/bin/bash

# =============================================================================
# Drug Repurposing Pipeline - Backend Startup Script
# =============================================================================

echo "🚀 Starting Drug Repurposing Pipeline Backend..."
echo ""

# Navigate to backend directory
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend

# Check if virtual environment exists
if [ ! -d "arvia" ]; then
    echo "❌ Virtual environment 'arvia' not found!"
    echo "Please create it first: python3 -m venv arvia"
    exit 1
fi

# Activate virtual environment
echo "📦 Activating virtual environment..."
source arvia/bin/activate

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  Warning: .env file not found!"
    echo "Using default values from config.py"
    echo ""
fi

# Verify configuration
echo "🔍 Verifying configuration..."
python -c "
from config import Config
import sys

print('✅ Configuration Status:')
print(f'   K2 Think API: {Config.K2_THINK_API_KEY[:10]}...')
print(f'   Azure OpenAI: {Config.AZURE_OPENAI_ENDPOINT}')

missing = []
if not Config.PINECONE_API_KEY:
    missing.append('Pinecone API Key')
if not Config.NEO4J_URI:
    missing.append('Neo4j URI')
if not Config.PUBMED_EMAIL:
    missing.append('PubMed Email')

if missing:
    print('')
    print('⚠️  Optional services not configured:')
    for m in missing:
        print(f'   - {m}')
    print('')
    print('Some features may not work without these credentials.')
    print('Add them to your .env file to enable all features.')
print('')
" || exit 1

# Start the backend
echo "🌟 Starting Flask backend on port 5005..."
echo "📍 Backend will be available at: http://localhost:5005"
echo ""
echo "Press CTRL+C to stop the server"
echo "================================================================"
echo ""

python app.py

