import os
import json
import logging
from typing import Dict, Any, List
import aiofiles

logger = logging.getLogger(__name__)

class ResponseBuilderService:
    def __init__(self, config):
        self.config = config
        
    def build_response(self, transaction_id: str, ocr_results: List[Dict], entity_results: List[Dict], source: str, request: Any) -> Dict[str, Any]:
        """
        Build the final response based on OCR and entity extraction results
        """
        try:
            # Create response directory
            response_dir = f"{self.config.logs_directory}/{transaction_id}/response"
            os.makedirs(response_dir, exist_ok=True)
            
            # Build results array for each page
            results = self._build_results_array(ocr_results, entity_results)
            
            # Build response structure
            response = {
                "results": results,
                "summary": self._build_summary(ocr_results, entity_results),
                "validation": self._build_validation_response(ocr_results, entity_results, source),
                "metadata": self._build_metadata(transaction_id, ocr_results, entity_results)
            }
            
            # Save response
            response_file = f"{response_dir}/final_response.json"
            with open(response_file, 'w') as f:
                json.dump(response, f, indent=2)
            
            logger.info(f"Response built successfully for transaction: {transaction_id}")
            return response
            
        except Exception as e:
            logger.error(f"Error building response: {str(e)}")
            return {
                "results": [],
                "error": f"Failed to build response: {str(e)}"
            }
    
    def _build_summary(self, ocr_results: List[Dict], entity_results: List[Dict]) -> Dict[str, Any]:
        """Build summary of the processing results"""
        total_pages = len(ocr_results)
        document_types = {}
        total_entities = 0
        avg_ocr_confidence = 0.0
        avg_entity_confidence = 0.0
        
        # Process OCR results
        ocr_confidences = []
        for ocr_result in ocr_results:
            doc_type = ocr_result.get("document_type")
            if doc_type:
                document_types[doc_type] = document_types.get(doc_type, 0) + 1
            
            ocr_confidences.append(ocr_result.get("confidence", 0.0))
        
        if ocr_confidences:
            avg_ocr_confidence = sum(ocr_confidences) / len(ocr_confidences)
        
        # Process entity results
        entity_confidences = []
        for entity_result in entity_results:
            entities = entity_result.get("entities", {})
            for entity_list in entities.values():
                total_entities += len(entity_list)
            
            entity_confidences.append(entity_result.get("confidence", 0.0))
        
        if entity_confidences:
            avg_entity_confidence = sum(entity_confidences) / len(entity_confidences)
        
        return {
            "total_pages": total_pages,
            "document_types": document_types,
            "total_entities_extracted": total_entities,
            "average_ocr_confidence": round(avg_ocr_confidence, 3),
            "average_entity_confidence": round(avg_entity_confidence, 3),
            "processing_status": "completed"
        }
    
    def _build_results_array(self, ocr_results: List[Dict], entity_results: List[Dict]) -> List[Dict]:
        """Build results array in the required format"""
        results = []
        
        for i, (ocr_result, entity_result) in enumerate(zip(ocr_results, entity_results)):
            page_result = {}
            doc_type = ocr_result.get("document_type", "Unknown")
            entities = entity_result.get("entities", {})

            # Special rule: If doc_type is E-DEPOSIT and TransitCod entity value is longer than 8, set to OTHER and clear entities
            transitcod_value = None
            if doc_type == "E-DEPOSIT":
                # Try to get TransitCod entity value (best confidence)
                entity_list = entities.get("TransitCod", [])
                if isinstance(entity_list, list) and entity_list:
                    best_entity = max(entity_list, key=lambda x: x.get("confidence", 0.0) if isinstance(x, dict) else 0.0)
                    if isinstance(best_entity, dict):
                        transitcod_value = best_entity.get("text", "")
                if transitcod_value is not None and len(transitcod_value) > 8:
                    doc_type = "OTHER"
                    entities = {}  # Clear all entities

            # Add document type
            page_result["documentType"] = {
                "confidenceScore": str(round(ocr_result.get("confidence", 0.0) * 100, 2)),
                "coordinate": {},
                "value": doc_type
            }

            # Add entity fields based on document type (skip for "OTHER" document types)
            if doc_type != "OTHER":
                entity_mapping = self.config.get_entity_mapping(doc_type)
                for field_name, entity_type in entity_mapping.items():
                    if entity_type in entities and entities[entity_type]:
                        try:
                            entity_list = entities[entity_type]
                            if isinstance(entity_list, list) and entity_list:
                                best_entity = max(entity_list, key=lambda x: x.get("confidence", 0.0) if isinstance(x, dict) else 0.0)
                                if isinstance(best_entity, dict):
                                    page_result[field_name] = {
                                        "confidenceScore": str(round(best_entity.get("confidence", 0.0) * 100, 2)),
                                        "coordinate": best_entity.get("bounding_poly", {}),
                                        "value": best_entity.get("text", "")
                                    }
                                else:
                                    page_result[field_name] = {
                                        "confidenceScore": "0",
                                        "coordinate": {},
                                        "value": ""
                                    }
                            else:
                                page_result[field_name] = {
                                    "confidenceScore": "0",
                                    "coordinate": {},
                                    "value": ""
                                }
                        except Exception as e:
                            logger.warning(f"Error processing entity {field_name}: {str(e)}")
                            page_result[field_name] = {
                                "confidenceScore": "0",
                                "coordinate": {},
                                "value": ""
                            }
                    else:
                        page_result[field_name] = {
                            "confidenceScore": "0",
                            "coordinate": {},
                            "value": ""
                        }
            else:
                logger.info(f"Document type is 'OTHER', skipping entity field mapping")

            # Add common fields that might not be in mapping
            common_fields = [
                "address1_houseNo", "address1_street", "address1_city", "address1_state", "address1_pincode",
                "address2_houseNo", "address2_street", "address2_city", "address2_state", "address2_pincode",
                "name", "father_name", "mother_name", "spouse_name", "date_of_birth", "gender",
                "pan_number", "aadhaar_number", "passport_number", "driving_license_number"
            ]
            for field in common_fields:
                if field not in page_result:
                    page_result[field] = {
                        "confidenceScore": "0",
                        "coordinate": {},
                        "value": ""
                    }
            results.append(page_result)
        return results
    
    def _build_pages_response(self, ocr_results: List[Dict], entity_results: List[Dict]) -> List[Dict]:
        """Build response for each page (legacy format)"""
        pages = []
        
        for i, (ocr_result, entity_result) in enumerate(zip(ocr_results, entity_results)):
            page_data = {
                "page_number": i + 1,
                "page_path": ocr_result.get("page_path", ""),
                "ocr": {
                    "text": ocr_result.get("text", ""),
                    "confidence": ocr_result.get("confidence", 0.0),
                    "document_type": ocr_result.get("document_type"),
                    "subtype": ocr_result.get("subtype")
                },
                "entities": self._format_entities(entity_result.get("entities", {})),
                "entity_confidence": entity_result.get("confidence", 0.0),
                "errors": []
            }
            
            # Add errors if any
            if "error" in ocr_result:
                page_data["errors"].append(f"OCR Error: {ocr_result['error']}")
            
            if "error" in entity_result:
                page_data["errors"].append(f"Entity Extraction Error: {entity_result['error']}")
            
            pages.append(page_data)
        
        return pages
    
    def _format_entities(self, entities: Dict[str, List]) -> Dict[str, Any]:
        """Format entities for response"""
        formatted_entities = {}
        
        for entity_type, entity_list in entities.items():
            if entity_list and isinstance(entity_list, list):
                try:
                    # Get the entity with highest confidence
                    best_entity = max(entity_list, key=lambda x: x.get("confidence", 0.0) if isinstance(x, dict) else 0.0)
                    
                    if isinstance(best_entity, dict):
                        formatted_entities[entity_type] = {
                            "value": best_entity.get("text", ""),
                            "confidence": best_entity.get("confidence", 0.0),
                            "normalized_value": best_entity.get("normalized_value"),
                            "all_occurrences": [
                                {
                                    "text": entity.get("text", "") if isinstance(entity, dict) else "",
                                    "confidence": entity.get("confidence", 0.0) if isinstance(entity, dict) else 0.0,
                                    "normalized_value": entity.get("normalized_value") if isinstance(entity, dict) else None
                                }
                                for entity in entity_list if isinstance(entity, dict)
                            ]
                        }
                except Exception as e:
                    logger.warning(f"Error formatting entity {entity_type}: {str(e)}")
                    formatted_entities[entity_type] = {
                        "value": "",
                        "confidence": 0.0,
                        "normalized_value": None,
                        "all_occurrences": []
                    }
        
        return formatted_entities
    
    def _build_validation_response(self, ocr_results: List[Dict], entity_results: List[Dict], source: str) -> Dict[str, Any]:
        """Build validation response"""
        validation = {
            "source_valid": True,
            "document_types_supported": True,
            "validation_errors": [],
            "warnings": []
        }
        
        # Validate source
        if not self.config.is_source_valid(source, "DUMMY"):  # Basic source validation
            validation["source_valid"] = False
            validation["validation_errors"].append(f"Invalid source: {source}")
        
        # Validate document types for source
        for ocr_result in ocr_results:
            doc_type = ocr_result.get("document_type")
            if doc_type and not self.config.is_source_valid(source, doc_type):
                validation["document_types_supported"] = False
                validation["validation_errors"].append(
                    f"Document type '{doc_type}' not supported for source '{source}'"
                )
        
        # Add warnings for low confidence
        for i, ocr_result in enumerate(ocr_results):
            if ocr_result.get("confidence", 0.0) < 0.5:
                validation["warnings"].append(
                    f"Low OCR confidence ({ocr_result.get('confidence', 0.0):.2f}) on page {i + 1}"
                )
        
        for i, entity_result in enumerate(entity_results):
            if entity_result.get("confidence", 0.0) < 0.5:
                validation["warnings"].append(
                    f"Low entity extraction confidence ({entity_result.get('confidence', 0.0):.2f}) on page {i + 1}"
                )
        
        return validation
    
    def _build_metadata(self, transaction_id: str, ocr_results: List[Dict], entity_results: List[Dict]) -> Dict[str, Any]:
        """Build metadata for the response"""
        return {
            "transaction_id": transaction_id,
            "processing_timestamp": self._get_current_timestamp(),
            "total_processing_time": "calculated_in_main",  # This would be calculated in main
            "ocr_engine": "google_document_ai",
            "entity_extraction_engine": "google_document_ai",
            "supported_document_types": list(self.config.document_type_keywords.keys()),
            "version": "1.0.0"
        }
    
    def _get_current_timestamp(self) -> str:
        """Get current timestamp in ISO format"""
        from datetime import datetime
        return datetime.now().isoformat()
    
    async def save_processing_log(self, transaction_id: str, processing_info: Dict[str, Any]):
        """Save processing log for the transaction"""
        try:
            log_dir = f"{self.config.logs_directory}/{transaction_id}"
            log_file = f"{log_dir}/processing_log.json"
            
            async with aiofiles.open(log_file, 'w') as f:
                await f.write(json.dumps(processing_info, indent=2))
                
        except Exception as e:
            logger.error(f"Error saving processing log: {str(e)}")
    
    def get_formatted_entities_by_type(self, entity_results: List[Dict]) -> Dict[str, List[str]]:
        """Get formatted entities grouped by type"""
        entities_by_type = {}
        
        for entity_result in entity_results:
            entities = entity_result.get("entities", {})
            for entity_type, entity_list in entities.items():
                if entity_type not in entities_by_type:
                    entities_by_type[entity_type] = []
                
                if isinstance(entity_list, list):
                    for entity in entity_list:
                        if isinstance(entity, dict):
                            entities_by_type[entity_type].append(entity.get("text", ""))
        
        return entities_by_type 
