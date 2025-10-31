#!/usr/bin/env python3
"""
Test script for Document AI Service
"""

import requests
import base64
import json
import os
from pathlib import Path

def create_test_image():
    """Create a simple test image with text"""
    from PIL import Image, ImageDraw, ImageFont
    
    # Create a simple image with text
    img = Image.new('RGB', (400, 200), color='white')
    draw = ImageDraw.Draw(img)
    
    # Add some text that looks like a PAN card
    text = "PERMANENT ACCOUNT NUMBER\nABCDE1234F\nName: JOHN DOE\nFather's Name: JAMES DOE"
    
    # Try to use a default font
    try:
        font = ImageFont.truetype("arial.ttf", 16)
    except:
        font = ImageFont.load_default()
    
    draw.text((20, 20), text, fill='black', font=font)
    
    # Save the image
    test_image_path = "test_pan_card.jpg"
    img.save(test_image_path)
    return test_image_path

def test_health_check():
    """Test health check endpoint"""
    try:
        response = requests.get("http://localhost:8000/health")
        if response.status_code == 200:
            print("✅ Health check passed")
            return True
        else:
            print(f"❌ Health check failed: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Health check failed: {str(e)}")
        return False

def test_document_processing():
    """Test document processing endpoint"""
    try:
        # Create test image
        test_image_path = create_test_image()
        
        # Read and encode image
        with open(test_image_path, 'rb') as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        
        # Prepare request
        payload = {
            "txnId": "test-txn-001",
            "docType": ".jpg",
            "type": "sync",
            "documentBlob": img_base64,
            "source": "KYC",
            "documentName": "test_pan_card.jpg",
            "caseNo": "CASE001",
            "documentId": "DOC001"
        }
        
        # Make request
        response = requests.post(
            "http://localhost:8000/process-document",
            json=payload,
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Document processing test passed")
            print(f"Transaction ID: {result.get('txnId')}")
            print(f"Original TxnId: test-txn-001")
            print(f"Case No: {result.get('caseNo')}")
            print(f"Document ID: {result.get('documentId')}")
            print(f"Processing Status: {result.get('caseProcessingStatus')}")
            print(f"Results Count: {len(result.get('results', []))}")
            
            # Print first result if available
            if result.get('results') and len(result['results']) > 0:
                first_result = result['results'][0]
                doc_type = first_result.get('documentType', {}).get('value', 'Unknown')
                print(f"Document Type: {doc_type}")
            
            return True
        else:
            print(f"❌ Document processing failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Document processing test failed: {str(e)}")
        return False
    finally:
        # Clean up test image
        if os.path.exists(test_image_path):
            os.remove(test_image_path)

def test_invalid_source():
    """Test invalid source validation"""
    try:
        # Create test image
        test_image_path = create_test_image()
        
        # Read and encode image
        with open(test_image_path, 'rb') as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        
        # Prepare request with invalid source
        payload = {
            "txnId": "test-txn-002",
            "docType": ".jpg",
            "type": "sync",
            "documentBlob": img_base64,
            "source": "INVALID_SOURCE",
            "documentName": "test_invalid_source.jpg"
        }
        
        # Make request
        response = requests.post(
            "http://localhost:8000/process-document",
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            if not result.get('caseProcessingStatus', True) and result.get('errorMessage'):
                print("✅ Invalid source validation test passed")
                return True
            else:
                print(f"❌ Invalid source validation failed: Expected error but got success")
                return False
        else:
            print(f"❌ Invalid source validation failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Invalid source test failed: {str(e)}")
        return False
    finally:
        # Clean up test image
        if os.path.exists(test_image_path):
            os.remove(test_image_path)

def test_invalid_document_type():
    """Test invalid document type validation"""
    try:
        # Create test image
        test_image_path = create_test_image()
        
        # Read and encode image
        with open(test_image_path, 'rb') as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        
        # Prepare request with invalid document type
        payload = {
            "txnId": "test-txn-003",
            "docType": ".invalid",
            "type": "sync",
            "documentBlob": img_base64,
            "source": "KYC",
            "documentName": "test_invalid_type.invalid"
        }
        
        # Make request
        response = requests.post(
            "http://localhost:8000/process-document",
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            if not result.get('caseProcessingStatus', True) and result.get('errorMessage'):
                print("✅ Invalid document type validation test passed")
                return True
            else:
                print(f"❌ Invalid document type validation failed: Expected error but got success")
                return False
        else:
            print(f"❌ Invalid document type validation failed: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Invalid document type test failed: {str(e)}")
        return False
    finally:
        # Clean up test image
        if os.path.exists(test_image_path):
            os.remove(test_image_path)

def test_multiple_same_txnid():
    """Test multiple requests with same txnId"""
    try:
        # Create test image
        test_image_path = create_test_image()
        
        # Read and encode image
        with open(test_image_path, 'rb') as img_file:
            img_base64 = base64.b64encode(img_file.read()).decode('utf-8')
        
        # Prepare request with same txnId
        payload = {
            "txnId": "test-txn-same",
            "docType": ".jpg",
            "type": "sync",
            "documentBlob": img_base64,
            "source": "KYC",
            "documentName": "test_same_txnid.jpg"
        }
        
        # Make first request
        response1 = requests.post(
            "http://localhost:8000/process-document",
            json=payload,
            timeout=30
        )
        
        # Make second request with same txnId
        response2 = requests.post(
            "http://localhost:8000/process-document",
            json=payload,
            timeout=30
        )
        
        if response1.status_code == 200 and response2.status_code == 200:
            result1 = response1.json()
            result2 = response2.json()
            
            txn_id_1 = result1.get('txnId', '')
            txn_id_2 = result2.get('txnId', '')
            
            # Check that both have unique transaction IDs
            if txn_id_1 != txn_id_2 and txn_id_1.startswith('test-txn-same--') and txn_id_2.startswith('test-txn-same--'):
                print("✅ Multiple same txnId test passed")
                print(f"First TxnId: {txn_id_1}")
                print(f"Second TxnId: {txn_id_2}")
                return True
            else:
                print(f"❌ Multiple same txnId test failed: Transaction IDs not unique")
                return False
        else:
            print(f"❌ Multiple same txnId test failed: {response1.status_code}, {response2.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ Multiple same txnId test failed: {str(e)}")
        return False
    finally:
        # Clean up test image
        if os.path.exists(test_image_path):
            os.remove(test_image_path)

def main():
    """Run all tests"""
    print("🧪 Testing Document AI Service")
    print("=" * 40)
    
    # Check if service is running
    if not test_health_check():
        print("\n❌ Service is not running. Please start the service first:")
        print("docker-compose up --build")
        return
    
    print("\n📋 Running tests...")
    
    # Test 1: Health check
    health_ok = test_health_check()
    
    # Test 2: Document processing
    processing_ok = test_document_processing()
    
    # Test 3: Invalid source validation
    validation_ok = test_invalid_source()
    
    # Test 4: Invalid document type validation
    doc_type_validation_ok = test_invalid_document_type()
    
    # Test 5: Multiple same txnId validation
    multiple_txnid_ok = test_multiple_same_txnid()
    
    # Summary
    print("\n" + "=" * 40)
    print("📊 Test Results:")
    print(f"Health Check: {'✅ PASS' if health_ok else '❌ FAIL'}")
    print(f"Document Processing: {'✅ PASS' if processing_ok else '❌ FAIL'}")
    print(f"Source Validation: {'✅ PASS' if validation_ok else '❌ FAIL'}")
    print(f"Document Type Validation: {'✅ PASS' if doc_type_validation_ok else '❌ FAIL'}")
    print(f"Multiple Same TxnId: {'✅ PASS' if multiple_txnid_ok else '❌ FAIL'}")
    
    if all([health_ok, processing_ok, validation_ok, doc_type_validation_ok, multiple_txnid_ok]):
        print("\n🎉 All tests passed! Service is working correctly.")
    else:
        print("\n⚠️  Some tests failed. Check the logs for more details.")

if __name__ == "__main__":
    main() 