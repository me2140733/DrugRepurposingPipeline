#!/bin/bash

# =============================================================================
# Drug Repurposing Pipeline - Frontend Startup Script
# =============================================================================

echo "🎨 Starting Drug Repurposing Pipeline Frontend..."
echo ""

# Navigate to frontend directory
cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-frontend

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
    echo ""
fi

# Check if backend is running
echo "🔍 Checking backend connection..."
if curl -s http://localhost:5005/health > /dev/null 2>&1; then
    echo "✅ Backend is running on http://localhost:5005"
else
    echo "⚠️  Backend not detected on http://localhost:5005"
    echo "Make sure to start the backend first!"
    echo ""
    echo "To start backend, run in another terminal:"
    echo "  cd /Users/shaurjyamandal/Downloads/drug-repurposing-pipeline-backend"
    echo "  source arvia/bin/activate"
    echo "  python app.py"
    echo ""
fi

# Start the frontend
echo ""
echo "🌟 Starting Vite development server..."
echo "📍 Frontend will be available at: http://localhost:5173"
echo ""
echo "Press CTRL+C to stop the server"
echo "================================================================"
echo ""

npm run dev

