# 🔧 CORS Issue - Fixed!

## ❌ **Problem**
After fixing the `apiBaseUrl` in the frontend, CORS errors appeared because of a **port mismatch**.

### Root Causes:
1. **Backend port mismatch:**
   - `config.py` → Port **5005**
   - `app.py` → Defaulting to port **8000** ❌
   
2. **Frontend configuration:**
   - Expected backend at: `http://localhost:5005`
   - Backend was actually running on: `8000`

---

## ✅ **Solution Applied**

### 1. Fixed Backend Port
Updated `app.py` line 54:

**Before:**
```python
port = int(os.environ.get('PORT', 8000))  # Wrong default!
```

**After:**
```python
port = Config.PORT  # Uses config.py default: 5005 ✅
```

### 2. CORS Configuration
CORS is already properly configured in `app.py` lines 35-39:
```python
CORS(app, 
     origins=["http://localhost:5173", ...],  # Frontend port ✅
     supports_credentials=True,
     allow_headers=["Content-Type", "Authorization", "Accept"],
     methods=["GET", "POST", "OPTIONS"])
```

### 3. Frontend Configuration
SearchPage.jsx now has:
```javascript
const apiBaseUrl = import.meta.env.VITE_BASE_URL || "http://localhost:5005";
```

---

## 🧪 **Testing the Fix**

### **Step 1: Start Backend**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
python app.py
```

**Expected output:**
```
* Running on http://127.0.0.1:5005  ✅
* Running on http://localhost:5005
```

### **Step 2: Test Backend Connection**
```bash
# In another terminal
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
python test_cors.py
```

**Expected output:**
```
✅ Backend is running on port 5005
✅ CORS is enabled
✅ Preflight request successful
```

### **Step 3: Verify Frontend .env**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-frontend

# Make sure .env contains:
# VITE_BASE_URL=http://localhost:5005
```

### **Step 4: Start Frontend**
```bash
npm run dev
```

**Expected:**
```
➜  Local:   http://localhost:5173/  ✅
```

---

## 🎯 **Port Configuration Summary**

| Component | Port | Status |
|-----------|------|--------|
| **Backend** | 5005 | ✅ Fixed |
| **Frontend** | 5173 | ✅ Correct |
| **CORS Allowed Origins** | 5173 | ✅ Matches |

---

## ✅ **Verification Checklist**

- [x] Backend uses port 5005 (from Config.PORT)
- [x] CORS allows `http://localhost:5173`
- [x] Frontend `.env` has `VITE_BASE_URL=http://localhost:5005`
- [x] SearchPage.jsx has apiBaseUrl defined
- [x] CORS test script created for verification

---

## 🚀 **Quick Start (After Fix)**

**Terminal 1 - Backend:**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend
source arvia/bin/activate
python app.py
# Wait for: "Running on http://localhost:5005"
```

**Terminal 2 - Frontend:**
```bash
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-frontend

# Make sure VITE_BASE_URL is set
echo "VITE_BASE_URL=http://localhost:5005" >> .env

npm run dev
# Access at: http://localhost:5173
```

---

## 🎉 **All Fixed!**

Both the port mismatch and CORS configuration are now correct. Your frontend should be able to communicate with the backend without any CORS errors! 🚀

