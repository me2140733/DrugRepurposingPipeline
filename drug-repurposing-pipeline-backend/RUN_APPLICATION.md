# 🚀 Running the Drug Repurposing Pipeline

## Quick Start Guide

### Prerequisites Checklist
- [ ] `.env` file created with your credentials
- [ ] Virtual environment activated (`arvia`)
- [ ] Dependencies installed
- [ ] Neo4j database running (if using knowledge graph features)

---

## 🔧 Step 1: Start the Backend

### Terminal 1 (Backend)

```bash
# Navigate to backend directory
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend

# Activate virtual environment
source arvia/bin/activate

# Verify configuration (optional)
python -c "from config import Config; print('✅ K2 Think:', Config.K2_THINK_API_KEY[:10]+'...'); print('✅ Azure OpenAI:', Config.AZURE_OPENAI_ENDPOINT)"

# Start the backend server
python app.py
```

**Expected Output:**
```
 * Running on http://127.0.0.1:5005
 * Running on http://localhost:5005
Press CTRL+C to quit
```

**Backend will be available at:** `http://localhost:5005`

---

## 🎨 Step 2: Start the Frontend

### Terminal 2 (Frontend) - New Terminal Window/Tab

```bash
# Navigate to frontend directory
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-frontend

# Install dependencies (if not done already)
npm install

# Start the development server
npm run dev
```

**Expected Output:**
```
VITE v... ready in ... ms

➜  Local:   http://localhost:5173/
➜  Network: use --host to expose
```

**Frontend will be available at:** `http://localhost:5173`

---

## 🧪 Step 3: Test the Application

### 1. **Open Your Browser**
Navigate to: `http://localhost:5173`

### 2. **Test Health Check**
- The frontend should automatically check backend health
- Look for a health status indicator

### 3. **Test Drug Repurposing Feature**
- Navigate to the drug repurposing page
- Enter a disease name (e.g., "Cystic Fibrosis", "Alzheimer's Disease")
- Click "Analyze" or "Get Recommendations"
- Wait for results

**What should happen:**
- ✅ K2 Think API will analyze and score drug candidates
- ✅ Azure OpenAI will generate embeddings if needed
- ✅ Results will show recommended drugs with scores

### 4. **Test Research Paper Query (if implemented)**
- Navigate to the research query page
- Enter a query (e.g., "What are the latest treatments for diabetes?")
- System will:
  - ✅ Fetch papers from PubMed
  - ✅ Generate embeddings with Azure OpenAI
  - ✅ Use K2 Think to answer questions

---

## 🔍 Monitoring & Debugging

### Backend Logs
Watch Terminal 1 for:
- API requests
- K2 Think API calls
- Azure OpenAI embedding calls
- Any errors

### Frontend Console
Open browser DevTools (F12) and check:
- Network tab for API calls
- Console for any JavaScript errors

### Common Issues

#### Issue: Backend won't start
```bash
# Check if port 5005 is already in use
lsof -ti:5005 | xargs kill -9  # Kill process on port 5005
python app.py  # Try again
```

#### Issue: Frontend can't connect to backend
- Check that backend is running on port 5005
- Check CORS settings
- Verify `VITE_BASE_URL` in frontend `.env` (should be `http://localhost:5005`)

#### Issue: "Missing credentials" errors
- Check your `.env` file has all required values
- Restart backend after editing `.env`

---

## 📊 API Endpoints to Test

You can test backend endpoints directly:

### 1. Health Check
```bash
curl http://localhost:5005/health
```

### 2. Disease Search (example)
```bash
curl -X POST http://localhost:5005/api/diseases/search \
  -H "Content-Type: application/json" \
  -d '{"query": "cystic fibrosis"}'
```

### 3. Drug Repurposing (example)
```bash
curl -X POST http://localhost:5005/api/repurpose \
  -H "Content-Type: application/json" \
  -d '{"disease": "cystic fibrosis", "top_n": 10}'
```

---

## 🎯 What's Using What

### During a typical session:

**K2 Think API** will be called for:
- Drug scoring and recommendations
- Answering research questions
- Text analysis

**Azure OpenAI** will be called for:
- Generating embeddings from research papers
- Vector similarity search

**You'll see this in the logs:**
```
Using K2 Think for LLM completion...
Using Azure OpenAI for embeddings...
```

---

## 🛑 Stopping the Application

### Stop Backend (Terminal 1)
Press `CTRL + C`

### Stop Frontend (Terminal 2)
Press `CTRL + C`

---

## 📝 Quick Reference

| Component | URL | Port |
|-----------|-----|------|
| Backend API | http://localhost:5005 | 5005 |
| Frontend UI | http://localhost:5173 | 5173 |
| Backend Health | http://localhost:5005/health | 5005 |

---

## 🎉 You're Ready!

Both your frontend and backend are now configured to use:
- **K2 Think** for all LLM operations
- **Azure OpenAI** for all embedding operations

Enjoy testing your hybrid AI-powered drug repurposing pipeline! 🚀

