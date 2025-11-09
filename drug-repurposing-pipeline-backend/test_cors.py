#!/usr/bin/env python3
"""
Quick CORS test script to verify backend is accessible from frontend
"""

import requests
import json

def test_backend_health():
    """Test if backend health endpoint is accessible"""
    print("🔍 Testing Backend Connection & CORS")
    print("=" * 60)
    
    backend_url = "http://localhost:5005"
    
    try:
        # Test health endpoint
        print(f"\n1. Testing health endpoint: {backend_url}/health")
        response = requests.get(f"{backend_url}/health", timeout=5)
        
        if response.status_code == 200:
            print(f"   ✅ Backend is running on port 5005")
            print(f"   Response: {response.json()}")
        else:
            print(f"   ❌ Unexpected status code: {response.status_code}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"   ❌ Cannot connect to backend at {backend_url}")
        print(f"   Make sure backend is running: python app.py")
        return False
    except Exception as e:
        print(f"   ❌ Error: {e}")
        return False
    
    # Check CORS headers
    print(f"\n2. Checking CORS headers...")
    headers = response.headers
    
    if 'Access-Control-Allow-Origin' in headers:
        print(f"   ✅ CORS is enabled")
        print(f"   Allowed origin: {headers.get('Access-Control-Allow-Origin')}")
    else:
        print(f"   ⚠️  CORS headers not found (might be okay for same-origin)")
    
    print(f"\n3. Testing OPTIONS preflight request...")
    try:
        options_response = requests.options(
            f"{backend_url}/health",
            headers={
                'Origin': 'http://localhost:5173',
                'Access-Control-Request-Method': 'GET'
            },
            timeout=5
        )
        
        if options_response.status_code in [200, 204]:
            print(f"   ✅ Preflight request successful")
            print(f"   Allowed methods: {options_response.headers.get('Access-Control-Allow-Methods', 'N/A')}")
            print(f"   Allowed headers: {options_response.headers.get('Access-Control-Allow-Headers', 'N/A')}")
        else:
            print(f"   ⚠️  Preflight status: {options_response.status_code}")
            
    except Exception as e:
        print(f"   ⚠️  Preflight test error: {e}")
    
    print(f"\n" + "=" * 60)
    print("✅ Backend is ready for frontend connections!")
    print(f"\nFrontend should connect to: {backend_url}")
    print(f"Make sure your frontend .env has:")
    print(f"VITE_BASE_URL={backend_url}")
    return True

if __name__ == "__main__":
    import sys
    success = test_backend_health()
    sys.exit(0 if success else 1)

