#!/bin/bash

# =============================================================================
# Create .env file from Backend.env and add K2 Think API settings
# =============================================================================

cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend

echo "🔧 Creating .env file with all configurations..."
echo ""

# Start with Backend.env content
cat Backend.env > .env

# Add K2 Think API settings
echo "" >> .env
echo "# K2 Think API Configuration (for LLM/Text Generation)" >> .env
echo "K2_THINK_API_KEY=IFM-jR8ImBGmYej0KKQF" >> .env
echo "K2_THINK_BASE_URL=https://llm-api.k2think.ai/v1/" >> .env
echo "LLM_MODEL=MBZUAI-IFM/K2-Think" >> .env
echo "LLM_MINI_MODEL=MBZUAI-IFM/K2-Think" >> .env

echo "✅ Created .env file with:"
echo "   - All credentials from Backend.env"
echo "   - K2 Think API settings"
echo ""
echo "📋 Configuration Summary:"
echo "   ✅ PORT: 5005"
echo "   ✅ Neo4j: Configured"
echo "   ✅ Pinecone: Configured"
echo "   ✅ PubMed: Configured"
echo "   ✅ TXGNN: Configured"
echo "   ✅ Azure OpenAI: Configured (for embeddings)"
echo "   ✅ K2 Think API: Configured (for LLM)"
echo ""
echo "🎉 All set! You can now run:"
echo "   python app.py"

