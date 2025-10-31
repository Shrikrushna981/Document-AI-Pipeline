#!/usr/bin/env python3
"""
Test script for Post Processing Service
Demonstrates entity post-processing functionality including special character removal and date normalization
"""

import asyncio
import json
import os
import sys
from datetime import datetime
import tempfile
import shutil
from unittest.mock import Mock

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from config.config import Config
from services.post_processing import PostProcessingService
from logging_setup import log_with_txn

async def test_post_processing():
    """Test the post-processing service with sample entity data"""
    
    # Initialize configuration and service
    config = Config()
    post_processing = PostProcessingService(config)
    
    # Sample entity results that would come from entity extraction
    sample_entity_results = [
        {
            "page_path": "sample_page_1.jpg",
            "document_type": "PAN_CARD",
            "subtype": "front",
            "entities": {
                "person_name": [
                    {
                        "text": "John@#$%^&*()_+Doe",
                        "confidence": 0.95,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "pan_number": [
                    {
                        "text": "ABCDE 1234 F",
                        "confidence": 0.98,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "date_of_birth": [
                    {
                        "text": "15/03/1990",
                        "confidence": 0.92,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "father_name": [
                    {
                        "text": "Robert@#$%^&*()_+Smith",
                        "confidence": 0.88,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ]
            },
            "confidence": 0.93
        },
        {
            "page_path": "sample_page_2.jpg",
            "document_type": "AADHAR_CARD",
            "subtype": "front",
            "entities": {
                "person_name": [
                    {
                        "text": "Jane@#$%^&*()_+Wilson",
                        "confidence": 0.94,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "aadhaar_number": [
                    {
                        "text": "1234 5678 9012",
                        "confidence": 0.97,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "date_of_birth": [
                    {
                        "text": "25-12-1985",
                        "confidence": 0.91,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "address": [
                    {
                        "text": "123@#$%^&*()_+Main@#$%^&*()_+Street@#$%^&*()_+City",
                        "confidence": 0.85,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ]
            },
            "confidence": 0.92
        },
        {
            "page_path": "sample_page_3.jpg",
            "document_type": "DRIVING_LICENSE",
            "subtype": "front",
            "entities": {
                "person_name": [
                    {
                        "text": "Mike@#$%^&*()_+Johnson",
                        "confidence": 0.96,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "license_number": [
                    {
                        "text": "DL-1234567890",
                        "confidence": 0.99,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "validity_date": [
                    {
                        "text": "31.12.2030",
                        "confidence": 0.93,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ],
                "vehicle_classes": [
                    {
                        "text": "LMV@#$%^&*()_+MCWG",
                        "confidence": 0.87,
                        "normalized_value": None,
                        "bounding_poly": None
                    }
                ]
            },
            "confidence": 0.94
        }
    ]
    
    print("=" * 80)
    print("POST PROCESSING SERVICE TEST")
    print("=" * 80)
    
    # Display available processors
    print(f"\nAvailable entity processors: {post_processing.get_available_processors()}")
    
    # Process entities
    transaction_id = f"test_post_processing_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    print(f"\nProcessing entities with transaction ID: {transaction_id}")
    
    try:
        processed_results = await post_processing.process_entities(sample_entity_results, transaction_id)
        
        print(f"\n✅ Post-processing completed successfully!")
        print(f"Processed {len(processed_results)} entity results")
        
        # Display processing results
        print("\n" + "=" * 80)
        print("PROCESSING RESULTS")
        print("=" * 80)
        
        for i, result in enumerate(processed_results):
            print(f"\n📄 Page {i+1}: {result['page_path']}")
            print(f"Document Type: {result['document_type']}")
            print(f"Subtype: {result['subtype']}")
            
            entities = result.get("entities", {})
            for entity_type, entity_list in entities.items():
                print(f"\n  🔍 {entity_type.upper()}:")
                for entity in entity_list:
                    original_text = entity.get("original_text", entity.get("text", ""))
                    processed_text = entity.get("text", "")
                    processing_applied = entity.get("processing_applied", "None")
                    
                    if original_text != processed_text:
                        print(f"    Original: '{original_text}'")
                        print(f"    Processed: '{processed_text}'")
                        print(f"    Processing: {processing_applied}")
                    else:
                        print(f"    Text: '{processed_text}' (no processing applied)")
        
        # Test custom processor addition
        print("\n" + "=" * 80)
        print("TESTING CUSTOM PROCESSOR")
        print("=" * 80)
        
        def custom_uppercase_processor(text: str) -> str:
            """Custom processor to convert text to uppercase"""
            return text.upper() if text else text
        
        # Add custom processor
        post_processing.add_custom_processor("custom_field", custom_uppercase_processor)
        print(f"Added custom processor for 'custom_field'")
        print(f"Updated available processors: {post_processing.get_available_processors()}")
        
        # Test the custom processor
        test_text = "hello world"
        processed_text = custom_uppercase_processor(test_text)
        print(f"Custom processor test: '{test_text}' -> '{processed_text}'")
        
        # Remove custom processor
        post_processing.remove_processor("custom_field")
        print(f"Removed custom processor for 'custom_field'")
        print(f"Final available processors: {post_processing.get_available_processors()}")
        
        print("\n" + "=" * 80)
        print("TEST COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        
    except Exception as e:
        print(f"\n❌ Error during post-processing: {str(e)}")
        log_with_txn(transaction_id, "TEST", f"Post-processing test failed: {str(e)}", "ERROR")

def test_individual_processors():
    """Test individual processor functions"""
    print("\n" + "=" * 80)
    print("INDIVIDUAL PROCESSOR TESTS")
    print("=" * 80)
    
    config = Config()
    post_processing = PostProcessingService(config)
    
    # Test special character removal
    test_cases = [
        ("John@#$%^&*()_+Doe", "JohnDoe"),
        ("123@#$%^&*()_+Main@#$%^&*()_+Street", "123MainStreet"),
        ("Hello@#$%^&*()_+World@#$%^&*()_+!", "HelloWorld"),
    ]
    
    print("\n🔧 Testing Special Character Removal:")
    for original, expected in test_cases:
        result = post_processing._remove_special_characters(original)
        status = "✅" if result == expected else "❌"
        print(f"  {status} '{original}' -> '{result}' (expected: '{expected}')")
    
    # Test date normalization
    date_test_cases = [
        ("15/03/1990", "1990-03-15"),
        ("25-12-1985", "1985-12-25"),
        ("31.12.2030", "2030-12-31"),
        ("01/01/2023", "2023-01-01"),
        ("15/03/90", "1990-03-15"),  # 2-digit year
        ("25-12-85", "1985-12-25"),  # 2-digit year
    ]
    
    print("\n📅 Testing Date Normalization:")
    for original, expected in date_test_cases:
        result = post_processing._normalize_date(original)
        status = "✅" if result == expected else "❌"
        print(f"  {status} '{original}' -> '{result}' (expected: '{expected}')")
    
    # Test ID number cleaning
    id_test_cases = [
        ("ABCDE 1234 F", "ABCDE1234F"),
        ("1234 5678 9012", "123456789012"),
        ("DL-1234567890", "DL1234567890"),
        ("PAN@#$%^&*()_+123456", "PAN123456"),
    ]
    
    print("\n🆔 Testing ID Number Cleaning:")
    for original, expected in id_test_cases:
        result = post_processing._clean_id_number(original)
        status = "✅" if result == expected else "❌"
        print(f"  {status} '{original}' -> '{result}' (expected: '{expected}')")

def test_e_deposit_date_processing():
    """Test e-deposit date processing functionality with various formats"""
    
    # Create a mock config
    config = Mock()
    config.logs_directory = tempfile.mkdtemp()
    
    # Create post-processing service
    service = PostProcessingService(config)
    
    # Test transaction ID
    transaction_id = "test_txn_123"
    
    # Test different OCR data with various date formats
    test_formats = [
        {
            "ocr_data": {"text": "Date format: YYYY DD MM"},
            "format_name": "YYYYDDMM",
            "test_cases": [
                {"input": "2023 15 03", "expected": "2023-03-15"},
                {"input": "2023-15-03", "expected": "2023-03-15"},
                {"input": "2023/15/03", "expected": "2023-03-15"},
                {"input": "20231503", "expected": "2023-03-15"},
            ]
        },
        {
            "ocr_data": {"text": "Date format: DD MM YYYY"},
            "format_name": "DDMMYYYY",
            "test_cases": [
                {"input": "15 03 2023", "expected": "2023-03-15"},
                {"input": "15-03-2023", "expected": "2023-03-15"},
                {"input": "15/03/2023", "expected": "2023-03-15"},
                {"input": "15032023", "expected": "2023-03-15"},
            ]
        },
        {
            "ocr_data": {"text": "Date format: MM DD YYYY"},
            "format_name": "MMDDYYYY",
            "test_cases": [
                {"input": "03 15 2023", "expected": "2023-03-15"},
                {"input": "03-15-2023", "expected": "2023-03-15"},
                {"input": "03/15/2023", "expected": "2023-03-15"},
                {"input": "03152023", "expected": "2023-03-15"},
            ]
        },
        {
            "ocr_data": {"text": "Date format: YYYY MM DD"},
            "format_name": "YYYYMMDD",
            "test_cases": [
                {"input": "2023 03 15", "expected": "2023-03-15"},
                {"input": "2023-03-15", "expected": "2023-03-15"},
                {"input": "2023/03/15", "expected": "2023-03-15"},
                {"input": "20230315", "expected": "2023-03-15"},
            ]
        }
    ]
    
    print("Testing e-deposit date processing with various formats...")
    
    for format_test in test_formats:
        print(f"\n--- Testing {format_test['format_name']} format ---")
        
        # Create logs directory structure
        logs_dir = os.path.join(config.logs_directory, transaction_id)
        os.makedirs(logs_dir, exist_ok=True)
        
        # Save OCR data
        ocr_file = os.path.join(logs_dir, "ocr_results.json")
        with open(ocr_file, 'w') as f:
            json.dump(format_test["ocr_data"], f)
        
        # Test date format detection
        detected_format = service._find_date_format_from_ocr(transaction_id)
        print(f"Detected format: {detected_format}")
        
        if detected_format == format_test["format_name"]:
            print(f"✓ Format detection PASSED for {format_test['format_name']}")
        else:
            print(f"✗ Format detection FAILED for {format_test['format_name']}")
        
        # Test each test case
        for i, test_case in enumerate(format_test["test_cases"]):
            result = service._process_e_deposit_date_with_ocr(test_case["input"], transaction_id)
            print(f"  Test {i+1}: '{test_case['input']}' -> '{result}' (expected: '{test_case['expected']}')")
            
            if result == test_case["expected"]:
                print(f"  ✓ Test {i+1} PASSED")
            else:
                print(f"  ✗ Test {i+1} FAILED")
        
        # Clean up OCR file for next test
        if os.path.exists(ocr_file):
            os.remove(ocr_file)
    
    # Test invalid cases
    print(f"\n--- Testing invalid cases ---")
    invalid_cases = [
        {"input": "12345678", "expected": "12345678"},  # Invalid date
        {"input": "2023", "expected": "2023"},  # Too short
        {"input": "2023150301", "expected": "2023150301"},  # Too long
        {"input": "", "expected": ""},  # Empty
        {"input": "abc12345", "expected": "abc12345"},  # Non-numeric
    ]
    
    for i, test_case in enumerate(invalid_cases):
        result = service._process_e_deposit_date_with_ocr(test_case["input"], transaction_id)
        print(f"  Invalid Test {i+1}: '{test_case['input']}' -> '{result}' (expected: '{test_case['expected']}')")
        
        if result == test_case["expected"]:
            print(f"  ✓ Invalid Test {i+1} PASSED")
        else:
            print(f"  ✗ Invalid Test {i+1} FAILED")
    
    # Cleanup
    shutil.rmtree(config.logs_directory)
    print(f"\n✓ All tests completed!")

if __name__ == "__main__":
    print("Starting Post Processing Service Tests...")
    
    # Run individual processor tests
    test_individual_processors()
    
    # Run main post-processing test
    asyncio.run(test_post_processing())
    
    # Run e-deposit date processing test
    test_e_deposit_date_processing()
    
    print("\nAll tests completed!") 