# Hybrid API Configuration Summary

## 🎯 **Configuration Overview**

The application now uses a **hybrid approach** with two different AI providers:

| **Component** | **Provider** | **Purpose** |
|---------------|--------------|-------------|
| **LLM / Text Generation** | ✅ **K2 Think API** | Chat completions, drug scoring, text analysis |
| **Embeddings** | ✅ **Azure OpenAI** | Vector embeddings for research papers, similarity search |

---

## 🔑 **API Credentials**

### **K2 Think API** (for LLM/Text)
```bash
K2_THINK_API_KEY=IFM-jR8ImBGmYej0KKQF
K2_THINK_BASE_URL=https://llm-api.k2think.ai/v1/
LLM_MODEL=MBZUAI-IFM/K2-Think
```

### **Azure OpenAI** (for Embeddings)
```bash
AZURE_OPENAI_ENDPOINT=https://renaiscent999.openai.azure.com/
AZURE_OPENAI_API_KEY=DXGmZaj52qPeeHjrSGBfRbuDavBIBUQ7kFsxHjbDsOyqbOJUN6lhJQQJ99BDACYeBjFXJ3w3AAABACOGQFCy
AZURE_EMBEDDINGS_DEPLOYMENT_NAME=text-embedding-ada-002
AZURE_EMBEDDINGS_API_VERSION=2025-01-01-preview
```

---

## 📊 **Use Cases Breakdown**

### ✅ **Uses K2 Think API** (LLM/Text)
1. **Drug Repurposing Analysis** 
   - Scoring drug candidates
   - GPT-based recommendations
   - Qualitative analysis

2. **Research Assistant Chat**
   - Answering questions about papers
   - Generating summaries
   - Text comprehension

3. **Knowledge Base Scoring**
   - Entity importance scoring
   - Biological process analysis

### ✅ **Uses Azure OpenAI** (Embeddings)
1. **Research Paper Processing**
   - Creating embeddings from paper text
   - Chunking and vectorization

2. **Vector Search**
   - Pinecone vector database storage
   - Similarity search for relevant chunks

3. **RAG System**
   - Embedding user questions
   - Finding similar content

---

## 📁 **Files Modified**

### **Configuration:**
- ✅ `config.py` - Added Azure OpenAI settings for embeddings

### **Services:**
- ✅ `services/embedding_service.py` - Now uses `AzureOpenAI` client
- ✅ `services/repurpose_service.py` - K2 Think for LLM, Azure for embeddings
- ✅ `services/rag_agent.py` - Hybrid: Azure embeddings + K2 Think LLM
- ✅ `services/query_service.py` - Updated to use both APIs

### **Main Scripts:**
- ✅ `main.py` - Updated service initialization

---

## 🔧 **Technical Implementation**

### **Embedding Service** (Azure OpenAI)
```python
from openai import AzureOpenAI

class EmbeddingService:
    def __init__(self, api_endpoint, api_key, api_version, embedding_deployment):
        self.client = AzureOpenAI(
            azure_endpoint=api_endpoint,
            api_key=api_key,
            api_version=api_version
        )
        self.embedding_deployment = embedding_deployment
    
    def create_embeddings(self, texts):
        response = self.client.embeddings.create(
            model=self.embedding_deployment,
            input=texts
        )
        return [data.embedding for data in response.data]
```

### **Drug Repurposing Service** (K2 Think)
```python
from openai import OpenAI

class DrugRepurposingService:
    def __init__(self, txgnn_service):
        # K2 Think for LLM/chat
        self.openai_client = OpenAI(
            api_key=Config.K2_THINK_API_KEY,
            base_url=Config.K2_THINK_BASE_URL
        )
        
        # Azure OpenAI for embeddings
        self.embedding_service = EmbeddingService(
            api_endpoint=Config.AZURE_OPENAI_ENDPOINT,
            api_key=Config.AZURE_OPENAI_API_KEY,
            api_version=Config.AZURE_EMBEDDINGS_API_VERSION,
            embedding_deployment=Config.AZURE_EMBEDDINGS_DEPLOYMENT_NAME
        )
```

### **RAG Agent** (Hybrid)
```python
from langchain_openai import AzureOpenAIEmbeddings, ChatOpenAI

class RAGAgent:
    def __init__(self, azure_endpoint, azure_api_key, azure_api_version, 
                 embedding_deployment, k2think_api_key, k2think_base_url, 
                 llm_model, pinecone_api_key, index_name):
        
        # Azure OpenAI for embeddings
        self.embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=azure_endpoint,
            api_key=azure_api_key,
            api_version=azure_api_version,
            azure_deployment=embedding_deployment,
        )
        
        # K2 Think for LLM
        llm = ChatOpenAI(
            api_key=k2think_api_key,
            base_url=k2think_base_url,
            model=llm_model,
            temperature=0.1,
        )
```

---

## 🧪 **Testing the Configuration**

### **Test Script**
```bash
python test_hybrid_apis.py
```

This will test:
1. ✅ K2 Think LLM (chat completion)
2. ✅ Azure OpenAI Embeddings
3. ✅ Hybrid RAG workflow

---

## 🚀 **Why This Configuration?**

### **Advantages:**

1. **Best of Both Worlds**
   - K2 Think: Specialized model for reasoning and analysis
   - Azure OpenAI: Proven, reliable embeddings

2. **Cost Optimization**
   - Use K2 Think for expensive LLM operations
   - Use Azure OpenAI for embeddings (standard, reliable)

3. **Reliability**
   - Azure OpenAI embeddings are well-tested
   - K2 Think provides specialized AI capabilities

4. **Flexibility**
   - Easy to switch embedding providers if needed
   - Easy to switch LLM providers if needed

---

## 📝 **Environment Variables**

Create or update `.env` file:

```bash
# K2 Think API (for LLM/Text Generation)
K2_THINK_API_KEY=IFM-jR8ImBGmYej0KKQF
K2_THINK_BASE_URL=https://llm-api.k2think.ai/v1/
LLM_MODEL=MBZUAI-IFM/K2-Think
LLM_MINI_MODEL=MBZUAI-IFM/K2-Think

# Azure OpenAI (for Embeddings Only)
AZURE_OPENAI_ENDPOINT=https://renaiscent999.openai.azure.com/
AZURE_OPENAI_API_KEY=DXGmZaj52qPeeHjrSGBfRbuDavBIBUQ7kFsxHjbDsOyqbOJUN6lhJQQJ99BDACYeBjFXJ3w3AAABACOGQFCy
AZURE_EMBEDDINGS_DEPLOYMENT_NAME=text-embedding-ada-002
AZURE_EMBEDDINGS_API_VERSION=2025-01-01-preview

# Other required credentials
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password

PINECONE_API_KEY=your_pinecone_key
PINECONE_ENV=us-east-1-aws

PUBMED_EMAIL=your_email@example.com
```

---

## ✅ **Verification Checklist**

- [x] K2 Think API configured for LLM
- [x] Azure OpenAI configured for embeddings
- [x] EmbeddingService uses Azure OpenAI
- [x] DrugRepurposingService uses K2 Think for LLM
- [x] RAGAgent uses both (Azure embeddings + K2 Think LLM)
- [x] All services updated
- [x] Configuration documented

---

## 🎉 **Ready to Use!**

Your backend now intelligently uses:
- **K2 Think** for all text generation and reasoning
- **Azure OpenAI** for all vector embeddings

Start the backend:
```bash
python app.py
```

Both APIs will be used automatically based on the operation type!

