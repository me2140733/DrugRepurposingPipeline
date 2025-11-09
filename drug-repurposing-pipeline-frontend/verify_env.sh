#!/bin/bash
echo "🔍 Checking Frontend .env Configuration"
echo "========================================"
if [ -f ".env" ]; then
    echo "✅ .env file exists"
    if grep -q "VITE_BASE_URL" .env; then
        echo "✅ VITE_BASE_URL is defined"
        echo ""
        echo "Current value:"
        grep "VITE_BASE_URL" .env
    else
        echo "⚠️  VITE_BASE_URL not found in .env"
        echo ""
        echo "Add this line to your .env file:"
        echo "VITE_BASE_URL=http://localhost:5005"
    fi
else
    echo "⚠️  .env file not found"
    echo ""
    echo "Create .env file with:"
    echo "VITE_BASE_URL=http://localhost:5005"
fi
echo ""
echo "Expected backend URL: http://localhost:5005"
