#!/usr/bin/env python3
"""
Comprehensive configuration verification script
"""

from config import Config
import sys

def verify_all_configs():
    print('🔍 Comprehensive Configuration Verification')
    print('=' * 70)
    
    all_good = True
    
    # Core Settings
    print('\n📌 CORE SETTINGS:')
    print(f'   Port: {Config.PORT} {"✅" if Config.PORT == 5005 else "⚠️"}')
    
    # K2 Think API (for LLM)
    print('\n🤖 K2 THINK API (LLM/Text Generation):')
    if Config.K2_THINK_API_KEY and Config.K2_THINK_BASE_URL:
        print(f'   ✅ API Key: {Config.K2_THINK_API_KEY[:15]}...')
        print(f'   ✅ Base URL: {Config.K2_THINK_BASE_URL}')
        print(f'   ✅ LLM Model: {Config.LLM_MODEL}')
    else:
        print(f'   ❌ K2 Think API not configured!')
        all_good = False
    
    # Azure OpenAI (for Embeddings)
    print('\n🔢 AZURE OPENAI (Embeddings Only):')
    if Config.AZURE_OPENAI_API_KEY and Config.AZURE_OPENAI_ENDPOINT:
        print(f'   ✅ Endpoint: {Config.AZURE_OPENAI_ENDPOINT}')
        print(f'   ✅ API Key: {Config.AZURE_OPENAI_API_KEY[:15]}...')
        print(f'   ✅ Embedding Model: {Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME}')
        print(f'   ✅ API Version: {Config.AZURE_EMBEDDINGS_API_VERSION}')
    else:
        print(f'   ❌ Azure OpenAI not configured!')
        all_good = False
    
    # Pinecone
    print('\n📊 PINECONE (Vector Database):')
    if Config.PINECONE_API_KEY:
        print(f'   ✅ API Key: {Config.PINECONE_API_KEY[:15]}...')
        print(f'   ✅ Environment: {Config.PINECONE_ENV}')
    else:
        print(f'   ❌ Pinecone not configured!')
        all_good = False
    
    # Neo4j
    print('\n🌐 NEO4J (Knowledge Graph):')
    if Config.NEO4J_URI:
        print(f'   ✅ URI: {Config.NEO4J_URI}')
        print(f'   ✅ Username: {Config.NEO4J_USERNAME}')
        print(f'   ✅ Password: {"*" * len(Config.NEO4J_PASSWORD)}')
    else:
        print(f'   ❌ Neo4j not configured!')
        all_good = False
    
    # PubMed
    print('\n📚 PUBMED (Research Papers):')
    if Config.PUBMED_EMAIL:
        print(f'   ✅ Email: {Config.PUBMED_EMAIL}')
    else:
        print(f'   ❌ PubMed email not configured!')
        all_good = False
    
    # TXGNN
    print('\n🧬 TXGNN (Drug Prediction):')
    if Config.TXGNN_BASE_URL:
        print(f'   ✅ Base URL: {Config.TXGNN_BASE_URL}')
        print(f'   ✅ Client ID: {Config.TXGNN_CLIENT_ID[:20]}...')
        print(f'   ✅ Username: {Config.TXGNN_USERNAME}')
    else:
        print(f'   ⚙️  TXGNN not configured (optional)')
    
    print('\n' + '=' * 70)
    
    if all_good:
        print('✅ ALL REQUIRED CONFIGURATIONS ARE PRESENT!')
        print('\n🎉 Your hybrid API setup is complete:')
        print('   🤖 K2 Think API → LLM/Text Generation')
        print('   🔢 Azure OpenAI → Embeddings')
        print('\n🚀 You can now start the backend:')
        print('   python app.py')
        return 0
    else:
        print('❌ SOME CONFIGURATIONS ARE MISSING!')
        print('\n📝 Check FINAL_SETUP_INSTRUCTIONS.md for help')
        return 1

if __name__ == '__main__':
    sys.exit(verify_all_configs())

