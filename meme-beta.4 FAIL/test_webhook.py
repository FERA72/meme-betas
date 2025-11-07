# test_webhook.py
"""
Test if webhook listener is working

Run this WHILE START_HERE.py is running to test webhook reception.
"""

import requests
import json

def test_webhook():
    """Send test webhook to localhost"""
    
    url = "http://localhost:8080/webhook/mint"
    
    # Fake webhook payload (simulating Helius format)
    payload = {
        "events": [
            {
                "type": "TOKEN_MINT",
                "mint": "TestMintAddress123456789",
                "symbol": "TEST",
                "name": "Test Token",
                "timestamp": "2025-01-19T12:00:00Z",
                "decimals": 9,
                "supply": 1000000000,
                "payer": "TestDeployerAddress123"
            }
        ]
    }
    
    print("🧪 Sending test webhook to http://localhost:8080/webhook/mint")
    print(f"📦 Payload: {json.dumps(payload, indent=2)}")
    print()
    
    try:
        response = requests.post(url, json=payload, timeout=5)
        
        print(f"✅ Response status: {response.status_code}")
        print(f"📄 Response text: {response.text}")
        print()
        
        if response.status_code == 200:
            print("✅ Webhook listener is working!")
            print("👀 Check START_HERE.py console for mint detection")
        else:
            print("❌ Unexpected response code")
            
    except requests.exceptions.ConnectionError:
        print("❌ Connection failed!")
        print("   Make sure START_HERE.py is running on port 8080")
    except Exception as e:
        print(f"❌ Error: {e}")


if __name__ == "__main__":
    test_webhook()
