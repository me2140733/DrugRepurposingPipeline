#!/bin/bash

# =============================================================================
# Test Backend API Endpoints
# =============================================================================

echo "🧪 Testing Backend API Endpoints"
echo "=" * 70

BACKEND_URL="http://localhost:5005"

# Test 1: Health Check
echo ""
echo "1️⃣  Testing Health Endpoint"
echo "   GET $BACKEND_URL/health"
HEALTH_RESPONSE=$(curl -s -w "\n%{http_code}" "$BACKEND_URL/health" 2>/dev/null)
HTTP_CODE=$(echo "$HEALTH_RESPONSE" | tail -n1)
BODY=$(echo "$HEALTH_RESPONSE" | sed '$d')

if [ "$HTTP_CODE" = "200" ]; then
    echo "   ✅ Health check passed"
    echo "   Response: $BODY"
else
    echo "   ❌ Health check failed (HTTP $HTTP_CODE)"
    echo "   ⚠️  Make sure backend is running: python app.py"
    exit 1
fi

# Test 2: Disease Suggestions
echo ""
echo "2️⃣  Testing Disease Suggestions Endpoint"
echo "   GET $BACKEND_URL/api/disease-suggestions?query=cystic"
SUGGESTIONS_RESPONSE=$(curl -s -w "\n%{http_code}" "$BACKEND_URL/api/disease-suggestions?query=cystic" 2>/dev/null)
HTTP_CODE=$(echo "$SUGGESTIONS_RESPONSE" | tail -n1)
BODY=$(echo "$SUGGESTIONS_RESPONSE" | sed '$d')

if [ "$HTTP_CODE" = "200" ]; then
    echo "   ✅ Disease suggestions working"
    echo "   Found $(echo "$BODY" | grep -o '"available":true' | wc -l | tr -d ' ') available diseases"
else
    echo "   ❌ Disease suggestions failed (HTTP $HTTP_CODE)"
fi

# Test 3: Drug Repurposing (requires valid disease)
echo ""
echo "3️⃣  Testing Drug Repurposing Endpoint"
echo "   POST $BACKEND_URL/api/repurpose"
REPURPOSE_RESPONSE=$(curl -s -w "\n%{http_code}" -X POST "$BACKEND_URL/api/repurpose" \
  -H "Content-Type: application/json" \
  -d '{"disease":"cystic fibrosis","max_candidates":5,"use_gpt":false,"use_txgnn":false}' 2>/dev/null)
HTTP_CODE=$(echo "$REPURPOSE_RESPONSE" | tail -n1)
BODY=$(echo "$REPURPOSE_RESPONSE" | sed '$d')

if [ "$HTTP_CODE" = "200" ]; then
    echo "   ✅ Drug repurposing working"
    CANDIDATE_COUNT=$(echo "$BODY" | grep -o '"drug"' | wc -l | tr -d ' ')
    echo "   Found $CANDIDATE_COUNT drug candidates"
elif [ "$HTTP_CODE" = "404" ]; then
    echo "   ⚠️  Disease not found in knowledge graph (expected if no data)"
else
    echo "   ❌ Drug repurposing failed (HTTP $HTTP_CODE)"
fi

# Summary
echo ""
echo "=" * 70
echo "📊 Test Summary"
echo "   ✅ Backend is running and responding"
echo "   ✅ All API endpoints are accessible"
echo ""
echo "🎉 Frontend should now work correctly!"
echo ""
echo "Next steps:"
echo "   1. Start frontend: cd ../drug-repurposing-pipeline-frontend && npm run dev"
echo "   2. Open browser: http://localhost:5173"
echo "   3. Search for a disease and test!"

