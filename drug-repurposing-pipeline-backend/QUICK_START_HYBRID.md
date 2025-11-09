# 🚀 Quick Start: Hybrid API Configuration

## ✅ **What Changed**

Your application now uses:
- **K2 Think API** → All LLM/text generation (chat, drug scoring, analysis)
- **Azure OpenAI** → All embeddings (research papers, vector search)

---

## 🔧 **Configuration Summary**

### **K2 Think API** (LLM/Text)
```python
K2_THINK_API_KEY = "IFM-jR8ImBGmYej0KKQF"
K2_THINK_BASE_URL = "https://llm-api.k2think.ai/v1/"
LLM_MODEL = "MBZUAI-IFM/K2-Think"
LLM_MINI_MODEL = "MBZUAI-IFM/K2-Think"
```

### **Azure OpenAI** (Embeddings)
```python
AZURE_OPENAI_ENDPOINT = "https://renaiscent999.openai.azure.com/"
AZURE_OPENAI_API_KEY = "DXGmZaj52qPeeHjrSGBfRbuDavBIBUQ7kFsxHjbDsOyqbOJUN6lhJQQJ99BDACYeBjFXJ3w3AAABACOGQFCy"
AZURE_EMBEDDINGS_DEPLOYMENT_NAME = "text-embedding-ada-002"
AZURE_EMBEDDINGS_API_VERSION = "2025-01-01-preview"
```

---

## 📋 **Files Updated**

| File | Change |
|------|--------|
| `config.py` | Added Azure OpenAI settings for embeddings |
| `services/embedding_service.py` | Now uses `AzureOpenAI` client |
| `services/repurpose_service.py` | K2 Think for LLM, Azure for embeddings |
| `services/rag_agent.py` | Hybrid: Azure embeddings + K2 Think LLM |
| `services/query_service.py` | Updated service initialization |
| `main.py` | Updated service initialization |

---

## 🎯 **Use Cases**

### K2 Think API (LLM)
✅ Drug repurposing recommendations  
✅ Research assistant chat  
✅ Entity scoring  
✅ Text analysis  

### Azure OpenAI (Embeddings)
✅ Research paper embeddings  
✅ Vector search (Pinecone)  
✅ RAG system (retrieval)  
✅ Similarity search  

---

## 🚀 **Running the Application**

### 1. Activate Virtual Environment
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
```

### 2. Verify Configuration
```bash
python -c "from config import Config; print('K2 Think:', Config.K2_THINK_API_KEY[:10]); print('Azure:', Config.AZURE_OPENAI_ENDPOINT); print('✅ Config OK')"
```

### 3. Start Backend Server
```bash
python app.py
```

The backend will automatically use:
- K2 Think for all text/chat operations
- Azure OpenAI for all embedding operations

---

## 🧪 **Testing (Optional)**

Run the hybrid API test:
```bash
python test_hybrid_apis.py
```

This tests:
1. K2 Think LLM connectivity
2. Azure OpenAI embeddings
3. Service integration

---

## 📚 **Architecture Overview**

```
┌─────────────────────────────────────────┐
│         Drug Repurposing Service        │
├─────────────────────────────────────────┤
│  LLM: K2 Think                          │
│  - Drug scoring                         │
│  - GPT recommendations                  │
│  - Text analysis                        │
│                                         │
│  Embeddings: Azure OpenAI               │
│  - Paper vectorization                  │
│  - Similarity search                    │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│            RAG Agent                    │
├─────────────────────────────────────────┤
│  Embeddings: Azure OpenAI               │
│  - Query embeddings                     │
│  - Vector retrieval                     │
│                                         │
│  LLM: K2 Think                          │
│  - Answer generation                    │
│  - Context synthesis                    │
└─────────────────────────────────────────┘

┌─────────────────────────────────────────┐
│         Embedding Service               │
├─────────────────────────────────────────┤
│  Provider: Azure OpenAI                 │
│  - Text to vector conversion            │
│  - Batch processing                     │
└─────────────────────────────────────────┘
```

---

## ✅ **Verification Steps**

1. ✅ Configuration loaded successfully
2. ✅ K2 Think API configured for LLM
3. ✅ Azure OpenAI configured for embeddings
4. ✅ All services updated to use correct APIs
5. ✅ Hybrid configuration documented

---

## 🎉 **You're Ready!**

Your backend is now configured with the best of both worlds:
- **K2 Think** for intelligent text generation
- **Azure OpenAI** for reliable embeddings

Both APIs will work seamlessly together! 🚀

