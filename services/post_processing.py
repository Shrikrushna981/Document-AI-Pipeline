import os
import json
import re
import aiofiles
from datetime import datetime
from typing import Dict, Any, List, Optional
from logging_setup import log_with_txn, post_processing_logger

class PostProcessingService:
    def __init__(self, config):
        self.config = config
        
        # Define entity processing rules
        self.entity_processors = {
            # Special character removal for text entities
            "person_name": self._remove_special_characters,
           
            # Date normalization for date entities
            "date_of_birth": self._normalize_date,
            "e_deposit_date": self._process_e_deposit_date,
            
            # ID number cleaning (remove spaces and special chars)
            "aadhaar_number": self._clean_id_number,
            "e_deposit_account_number": self._clean_e_deposit_account_number,
        }
    
    async def process_entities(self, entity_results: List[Dict[str, Any]], transaction_id: str) -> List[Dict[str, Any]]:
        """
        Process entities with custom post-processing rules
        """
        try:
            log_with_txn(transaction_id, "POST_PROCESSING", "Starting entity post-processing")
            
            # Create post-processing directory
            post_process_dir = f"{self.config.logs_directory}/{transaction_id}/post_processing"
            os.makedirs(post_process_dir, exist_ok=True)
            
            processed_results = []
            
            for i, entity_result in enumerate(entity_results):
                log_with_txn(transaction_id, "POST_PROCESSING", f"Processing entities for page {i+1}")
                
                processed_entities = await self._process_entity_result(entity_result, transaction_id)
                processed_results.append(processed_entities)
                
                # Save processed entities
                page_name = os.path.basename(entity_result.get("page_path", f"page_{i+1}")).replace('.jpg', '')
                processed_file = f"{post_process_dir}/{page_name}_processed_entities.json"
                
                async with aiofiles.open(processed_file, 'w') as f:
                    await f.write(json.dumps(processed_entities, indent=2))
                
                log_with_txn(transaction_id, "POST_PROCESSING", f"Page {i+1} post-processing completed")
            
            # Save post-processing summary
            await self._save_post_processing_summary(transaction_id, processed_results)
            
            log_with_txn(transaction_id, "POST_PROCESSING", "Entity post-processing completed successfully")
            return processed_results
            
        except Exception as e:
            log_with_txn(transaction_id, "POST_PROCESSING", f"Error in post-processing: {str(e)}", "ERROR")
            return entity_results  # Return original results if processing fails
    
    async def _process_entity_result(self, entity_result: Dict[str, Any], transaction_id: str) -> Dict[str, Any]:
        """Process entities in a single result"""
        try:
            processed_result = entity_result.copy()
            entities = processed_result.get("entities", {})
            processed_entities = {}
            
            for entity_type, entity_list in entities.items():
                processed_entity_list = []
                
                for entity in entity_list:
                    processed_entity = entity.copy()
                    
                    # Apply custom processing based on entity type
                    if entity_type in self.entity_processors:
                        original_text = entity.get("text", "")
                        processed_text = self.entity_processors[entity_type](original_text)
                        if processed_text != original_text:
                            log_with_txn(transaction_id, "POST_PROCESSING", 
                                       f"Processed {entity_type}: '{original_text}' -> '{processed_text}'")
                        processed_entity["text"] = processed_text
                        processed_entity["original_text"] = original_text
                        processed_entity["processing_applied"] = entity_type
                    processed_entity_list.append(processed_entity)
                processed_entities[entity_type] = processed_entity_list
            
            processed_result["entities"] = processed_entities
            return processed_result
            
        except Exception as e:
            log_with_txn(transaction_id, "POST_PROCESSING", f"Error processing entity result: {str(e)}", "ERROR")
            return entity_result
    
    def _remove_special_characters(self, text: str) -> str:
        """Remove special characters from text while preserving spaces and basic punctuation"""
        if not text:
            return text
        
        # Remove special characters but keep letters, numbers, spaces, and basic punctuation
        cleaned = re.sub(r'[^\w\s\.\,\-\/]', '', text)
        
        # Remove extra whitespace
        cleaned = re.sub(r'\s+', ' ', cleaned).strip()
        
        return cleaned
    
    def _normalize_date(self, date_text: str) -> str:
        """Normalize date format to YYYY-MM-DD"""
        if not date_text:
            return date_text
        
        try:
            # Remove special characters first
            cleaned_date = self._remove_special_characters(date_text)
            
            # Common date patterns
            date_patterns = [
                # DD/MM/YYYY or DD-MM-YYYY
                r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})',
                # DD/MM/YY or DD-MM-YY
                r'(\d{1,2})[/\-](\d{1,2})[/\-](\d{2})',
                # YYYY/MM/DD or YYYY-MM-DD
                r'(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})',
                # DD.MM.YYYY
                r'(\d{1,2})\.(\d{1,2})\.(\d{4})',
                # DD.MM.YY
                r'(\d{1,2})\.(\d{1,2})\.(\d{2})',
            ]
            
            for pattern in date_patterns:
                match = re.search(pattern, cleaned_date)
                if match:
                    groups = match.groups()
                    
                    if len(groups[0]) == 4:  # YYYY-MM-DD format
                        year, month, day = groups
                    elif len(groups[2]) == 4:  # DD-MM-YYYY format
                        day, month, year = groups
                    elif len(groups[2]) == 2:  # DD-MM-YY format
                        day, month, year = groups
                        year = f"20{year}" if int(year) < 50 else f"19{year}"
                    else:  # YY-MM-DD format
                        year, month, day = groups
                        year = f"20{year}" if int(year) < 50 else f"19{year}"
                    
                    # Validate and format
                    try:
                        day, month, year = int(day), int(month), int(year)
                        if 1 <= day <= 31 and 1 <= month <= 12 and 1900 <= year <= 2100:
                            return f"{year:04d}-{month:02d}-{day:02d}"
                    except ValueError:
                        continue
            
            # If no pattern matches, try parsing with datetime
            try:
                # Try common date formats
                for fmt in ['%d/%m/%Y', '%d-%m-%Y', '%Y/%m/%d', '%Y-%m-%d', '%d.%m.%Y']:
                    try:
                        parsed_date = datetime.strptime(cleaned_date, fmt)
                        return parsed_date.strftime('%Y-%m-%d')
                    except ValueError:
                        continue
            except Exception:
                pass
            
            # Return cleaned text if no valid date found
            return cleaned_date
            
        except Exception as e:
            post_processing_logger.warning(f"Date normalization failed for '{date_text}': {str(e)}")
            return date_text
    
    def _clean_id_number(self, id_text: str) -> str:
        """Clean ID numbers by removing spaces and special characters"""
        if not id_text:
            return id_text
        
        # Remove all non-alphanumeric characters
        cleaned = re.sub(r'[^\w]', '', id_text.upper())
        
        return cleaned
    
    def _clean_e_deposit_account_number(self, account_text: str) -> str:
        """Clean e-deposit account numbers by removing all non-numeric characters and combining numbers"""
        if not account_text:
            return account_text
        
        # Remove all non-numeric characters and combine the numbers
        cleaned = re.sub(r'[^\d]', '', account_text)
        
        return cleaned
    
    def _process_e_deposit_date(self, date_text: str) -> str:
        """
        Process e-deposit date by formatting 8-digit numbers based on the last 4 digits rule.
        If last 4 digits > 2012, format as DD-MM-YYYY; else, format as YYYY-MM-DD.
        """
        if not date_text:
            return date_text
        try:
            numbers_only = re.sub(r'[^\d]', '', date_text)
            if len(numbers_only) != 8:
                return date_text
            last_four = int(numbers_only[-4:])
            if last_four > 2012:
                # Format as DD-MM-YYYY
                return f"{numbers_only[:2]}-{numbers_only[2:4]}-{numbers_only[4:]}"
            else:
                # Format as YYYY-MM-DD
                return f"{numbers_only[:4]}-{numbers_only[4:6]}-{numbers_only[6:]}"
        except Exception as e:
            post_processing_logger.warning(f"Error processing e-deposit date '{date_text}': {str(e)}")
            return date_text
    
    async def _save_post_processing_summary(self, transaction_id: str, processed_results: List[Dict[str, Any]]):
        """Save post-processing summary"""
        try:
            post_process_dir = f"{self.config.logs_directory}/{transaction_id}/post_processing"
            summary_file = f"{post_process_dir}/post_processing_summary.json"
            
            summary = {
                "total_pages": len(processed_results),
                "processing_rules_applied": list(self.entity_processors.keys()),
                "processed_entities": {},
                "processing_stats": {
                    "total_entities_processed": 0,
                    "entities_with_changes": 0,
                    "processing_errors": 0
                }
            }
            
            for result in processed_results:
                entities = result.get("entities", {})
                for entity_type, entity_list in entities.items():
                    if entity_type not in summary["processed_entities"]:
                        summary["processed_entities"][entity_type] = 0
                    
                    summary["processed_entities"][entity_type] += len(entity_list)
                    summary["processing_stats"]["total_entities_processed"] += len(entity_list)
                    
                    for entity in entity_list:
                        if "processing_applied" in entity:
                            summary["processing_stats"]["entities_with_changes"] += 1
            
            async with aiofiles.open(summary_file, 'w') as f:
                await f.write(json.dumps(summary, indent=2))
                
        except Exception as e:
            log_with_txn(transaction_id, "POST_PROCESSING", f"Error saving post-processing summary: {str(e)}", "ERROR")
    
    def add_custom_processor(self, entity_type: str, processor_func):
        """Add custom processor for specific entity type"""
        self.entity_processors[entity_type] = processor_func
        post_processing_logger.info(f"Added custom processor for entity type: {entity_type}")
    
    def remove_processor(self, entity_type: str):
        """Remove processor for specific entity type"""
        if entity_type in self.entity_processors:
            del self.entity_processors[entity_type]
            post_processing_logger.info(f"Removed processor for entity type: {entity_type}")
    
    def get_available_processors(self) -> List[str]:
        """Get list of available entity processors"""
        return list(self.entity_processors.keys()) 