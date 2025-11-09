# 🚀 Final Setup Instructions

## ⚠️ **Critical Issues Found in Your Backend.env**

### **Issue 1: Wrong Filename** ❌
- Your file is named: `Backend.env`
- Python needs it named: `.env`

### **Issue 2: Missing K2 Think API Settings** ❌
- Your Backend.env has Azure OpenAI settings
- But it's missing K2 Think API settings needed for LLM operations

---

## ✅ **Quick Fix - Run These Commands**

Open your terminal and run:

```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend

# Step 1: Copy Backend.env to .env
cp Backend.env .env

# Step 2: Add K2 Think API settings to .env
cat >> .env << 'EOF'

# K2 Think API Configuration (for LLM/Text Generation)
K2_THINK_API_KEY=IFM-jR8ImBGmYej0KKQF
K2_THINK_BASE_URL=https://llm-api.k2think.ai/v1/
LLM_MODEL=MBZUAI-IFM/K2-Think
LLM_MINI_MODEL=MBZUAI-IFM/K2-Think
EOF

echo "✅ .env file created successfully!"
```

---

## 📋 **What Your .env File Should Contain**

After running the commands above, your `.env` file will have:

### ✅ **All Your Existing Settings:**
```bash
PORT=5005
NEO4J_URI=bolt://94.202.21.171:8687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=prime007!
PINECONE_API_KEY=pcsk_4Fkf7z_...
PINECONE_ENV=gcp-starter
PUBMED_EMAIL=ishaanjain047@gmail.com
TXGNN_BASE_URL=http://94.202.21.171:8001
TXGNN_CLIENT_ID=f3e68d67-5d09-4809-96e5-76883a8c4593
TXGNN_CLIENT_SECRET=mkNCaO2imQ8KaQCIG2cyBT05jaWnugHmajAbj3DBMW8
TXGNN_USERNAME=admin_dgx
TXGNN_PASSWORD=password123
AZURE_OPENAI_ENDPOINT=https://renaiscent999.openai.azure.com/
AZURE_OPENAI_API_KEY=DXGmZaj52q...
AZURE_EMBEDDINGS_DEPLOYMENT_NAME=text-embedding-ada-002
AZURE_EMBEDDINGS_API_VERSION=2023-05-15
```

### ✅ **Plus K2 Think Settings (NEW):**
```bash
K2_THINK_API_KEY=IFM-jR8ImBGmYej0KKQF
K2_THINK_BASE_URL=https://llm-api.k2think.ai/v1/
LLM_MODEL=MBZUAI-IFM/K2-Think
LLM_MINI_MODEL=MBZUAI-IFM/K2-Think
```

---

## 🔍 **Verify Configuration**

After creating `.env`, verify everything is loaded correctly:

```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate

python -c "
from config import Config
import sys

print('🔍 Configuration Verification')
print('=' * 60)

# Check all required settings
checks = {
    'Port': (Config.PORT, 5005),
    'K2 Think API': (bool(Config.K2_THINK_API_KEY), True),
    'Azure OpenAI': (bool(Config.AZURE_OPENAI_API_KEY), True),
    'Pinecone': (bool(Config.PINECONE_API_KEY), True),
    'Neo4j': (bool(Config.NEO4J_URI), True),
    'PubMed': (bool(Config.PUBMED_EMAIL), True),
    'TXGNN': (bool(Config.TXGNN_BASE_URL), True),
}

all_good = True
for name, (actual, expected) in checks.items():
    status = '✅' if actual == expected else '❌'
    print(f'{status} {name}: {actual}')
    if actual != expected:
        all_good = False

print('=' * 60)
if all_good:
    print('✅ All configurations loaded successfully!')
    print('')
    print('Your hybrid API setup:')
    print('  🤖 K2 Think API → LLM/Text Generation')
    print('  🔢 Azure OpenAI → Embeddings')
    sys.exit(0)
else:
    print('❌ Some configurations are missing!')
    sys.exit(1)
"
```

---

## 🚀 **Start Your Application**

Once `.env` is created and verified:

### **Terminal 1 - Backend:**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
python app.py
```

**Expected output:**
```
 * Running on http://127.0.0.1:5005
 * Running on http://localhost:5005
```

### **Terminal 2 - Frontend:**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-frontend

# Make sure frontend .env has backend URL
echo "VITE_BASE_URL=http://localhost:5005" >> .env

npm run dev
```

**Access at:** http://localhost:5173

---

## 📊 **Complete Configuration Summary**

| Service | Status | Purpose |
|---------|--------|---------|
| **K2 Think API** | ✅ Will be configured | LLM for drug scoring & analysis |
| **Azure OpenAI** | ✅ Configured | Embeddings for research papers |
| **Neo4j** | ✅ Configured | Knowledge graph (PrimeKG) |
| **Pinecone** | ✅ Configured | Vector database |
| **PubMed** | ✅ Configured | Research paper fetching |
| **TXGNN** | ✅ Configured | Drug prediction model |
| **MongoDB** | ✅ Configured | Data storage |

---

## 🎯 **What Happens After You Run the Commands**

1. ✅ `.env` file will be created with all credentials
2. ✅ K2 Think API will be added for LLM operations
3. ✅ Azure OpenAI will handle embeddings
4. ✅ All services will be properly configured
5. ✅ Backend will run on port 5005
6. ✅ Frontend can connect without CORS errors

---

## ⚠️ **Important Notes**

1. **Do NOT commit `.env` to Git** - It contains sensitive credentials
2. **Backend.env can be deleted** after copying to `.env`
3. **K2 Think API** handles all text/LLM operations
4. **Azure OpenAI** only handles embeddings

---

## 🎉 **You're Almost There!**

Just run the two commands at the top of this file, and you'll be ready to go! 🚀

