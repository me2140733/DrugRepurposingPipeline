#!/bin/bash

# Example script for running the standalone knowledge base creator
# Updated for PrimeKG-based GO term retrieval

echo "🧬 Standalone Knowledge Base Creator - PrimeKG Enhanced + MongoDB"
echo "================================================================="

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔄 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📚 Installing dependencies..."
pip install -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠️  .env file not found. Please copy env_example.txt to .env and configure your credentials."
    echo "   cp env_example.txt .env"
    echo "   Then edit .env with your Neo4j, MongoDB Atlas, and Azure OpenAI credentials."
    exit 1
fi

echo ""
echo "🧪 Testing PrimeKG connectivity..."
echo "================================="
python test_primekg_queries.py

if [ $? -ne 0 ]; then
    echo "❌ PrimeKG connectivity test failed. Please check your Neo4j configuration."
    exit 1
fi

echo ""
echo "🧪 Testing MongoDB Atlas connectivity..."
echo "======================================="
python test_mongodb.py

if [ $? -ne 0 ]; then
    echo "⚠️  MongoDB Atlas connectivity test failed. Proceeding without caching..."
fi

echo ""
echo "🏥 Creating knowledge bases for example diseases..."
echo "=================================================="

# Array of example diseases
diseases=(
    "cystic fibrosis"
    "autism spectrum disorder"
    "alzheimer disease"
)

# Create knowledge bases
for disease in "${diseases[@]}"; do
    echo ""
    echo "🔬 Processing: $disease"
    echo "----------------------------------------"
    
    # Run the knowledge base creator
    python main.py --disease "$disease" --output-dir ./example_output
    
    if [ $? -eq 0 ]; then
        echo "✅ Successfully created knowledge base for: $disease"
    else
        echo "❌ Failed to create knowledge base for: $disease"
    fi
done

echo ""
echo "📊 Summary of created knowledge bases:"
echo "====================================="
ls -la ./example_output/

echo ""
echo "🎉 Example run completed!"
echo ""
echo "📋 Next steps:"
echo "  1. Review the generated knowledge base files in ./example_output/"
echo "  2. Compare unscored (*_kb.json) vs scored (*_kb_scored.json) files"
echo "  3. Modify main.py parameters as needed for your use case"
echo ""
echo "💡 Tips:"
echo "  - Use --verbose for detailed logging"
echo "  - Use --skip-neo4j-check to bypass disease verification"
echo "  - Customize --output-dir for different output locations" 