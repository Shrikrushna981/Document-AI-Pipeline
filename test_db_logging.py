#!/usr/bin/env python3
"""
Test script for Database Storage functionality
"""

import os
import sys
import asyncio
from datetime import datetime
from dotenv import load_dotenv

# Add the current directory to Python path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from services.db_logger import DatabaseLogger
from config.config import Config
from logging_setup import log_start, log_success, log_failure, main_logger

def test_database_storage():
    """Test the database storage functionality"""
    
    # Load environment variables
    load_dotenv()
    
    try:
        print("🧪 Testing Database Storage Functionality")
        print("=" * 50)
        
        # Initialize configuration and database logger
        config = Config()
        db_logger = DatabaseLogger(config)
        
        # Test data
        test_txn_id = f"test-txn-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        start_time = datetime.now().strftime("%H:%M:%S")
        end_time = datetime.now().strftime("%H:%M:%S")
        
        # Test request data
        request_data = {
            'txnId': test_txn_id,
            'docType': '.pdf',
            'type': 'sync',
            'documentBlob': 'base64_encoded_document_data_here...',
            'source': 'KYC',
            'documentName': 'test_document.pdf',
            'caseNo': 'TEST001',
            'documentId': 'DOC001'
        }
        
        # Test response data
        response_data = {
            'caseNo': 'TEST001',
            'caseProcessingRemarks': 'Document processed successfully',
            'caseProcessingStatus': True,
            'documentBlob': '',
            'documentId': 'DOC001',
            'documentName': 'test_document.pdf',
            'errorMessage': '',
            'results': [
                {
                    'documentType': {
                        'confidenceScore': '85.5',
                        'value': 'PAN_CARD'
                    },
                    'name': {
                        'confidenceScore': '95.2',
                        'value': 'JOHN DOE'
                    }
                }
            ],
            'statusCode': 200,
            'txnId': test_txn_id,
            'source': 'KYC'
        }
        
        print(f"📝 Test Transaction ID: {test_txn_id}")
        print(f"⏰ Start Time: {start_time}")
        print(f"⏰ End Time: {end_time}")
        
        # Test request storage
        print("\n🔍 Testing Request Packet Storage...")
        async def test_request_storage():
            result = await db_logger.store_request_packet(test_txn_id, request_data, start_time)
            if result:
                print("✅ Request packet storage test passed")
            else:
                print("❌ Request packet storage test failed")
            return result
        
        # Test response storage
        print("\n🔍 Testing Response Packet Storage...")
        async def test_response_storage():
            result = await db_logger.store_response_packet(test_txn_id, response_data, start_time, end_time)
            if result:
                print("✅ Response packet storage test passed")
            else:
                print("❌ Response packet storage test failed")
            return result
        
        # Run tests
        async def run_tests():
            print("\n🚀 Running Database Storage Tests...")
            
            # Test individual storage
            request_result = await test_request_storage()
            response_result = await test_response_storage()
            
            # Summary
            print("\n📊 Test Summary:")
            print(f"   Request Storage: {'✅ PASS' if request_result else '❌ FAIL'}")
            print(f"   Response Storage: {'✅ PASS' if response_result else '❌ FAIL'}")
            
            if request_result and response_result:
                print("\n🎉 All database storage tests passed!")
                return True
            else:
                print("\n💥 Some database storage tests failed!")
                return False
        
        # Run the async tests
        success = asyncio.run(run_tests())
        return success
        
    except Exception as e:
        print(f"❌ Database storage test failed with error: {str(e)}")
        return False

def test_database_connection():
    """Test database connection"""
    try:
        print("\n🔍 Testing Database Connection...")
        
        from db import get_connection
        
        database = os.getenv("MSSQL_DATABASE", "your_database_name")
        conn = get_connection(database)
        
        if conn:
            print("✅ Database connection test passed")
            conn.close()
            return True
        else:
            print("❌ Database connection test failed")
            return False
            
    except Exception as e:
        print(f"❌ Database connection test failed with error: {str(e)}")
        return False

def main():
    """Main test function"""
    print("🧪 Document AI Database Storage Test Suite")
    print("=" * 60)
    
    # Check environment variables
    required_env_vars = [
        "MSSQL_SERVER", "MSSQL_USERNAME", "MSSQL_PASSWORD", "MSSQL_DATABASE"
    ]
    
    missing_vars = []
    for var in required_env_vars:
        if not os.getenv(var):
            missing_vars.append(var)
    
    if missing_vars:
        print(f"❌ Missing required environment variables: {', '.join(missing_vars)}")
        print("Please set these variables in your .env file or environment")
        return False
    
    print("✅ All required environment variables are set")
    
    # Test database connection
    connection_success = test_database_connection()
    
    if not connection_success:
        print("\n💥 Database connection failed. Please check your database configuration.")
        return False
    
    # Test database storage
    storage_success = test_database_storage()
    
    if storage_success:
        print("\n🎉 All tests completed successfully!")
        return True
    else:
        print("\n💥 Some tests failed. Please check the logs above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1) 