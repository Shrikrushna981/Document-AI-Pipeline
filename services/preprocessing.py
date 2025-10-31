import os
import logging
from typing import List, Dict, Any
from PIL import Image
import fitz  # PyMuPDF
import aiofiles
import asyncio

logger = logging.getLogger(__name__)

def log_with_txn(txn_id: str, stage: str, message: str, level: str = "INFO"):
    """Log message with transaction ID and stage for easy tracing"""
    log_message = f"{{txn_id: {txn_id}}} {{stage: {stage}}} {message}"
    if level.upper() == "ERROR":
        logger.error(log_message)
    elif level.upper() == "WARNING":
        logger.warning(log_message)
    elif level.upper() == "DEBUG":
        logger.debug(log_message)
    else:
        logger.info(log_message)

class PreprocessingService:
    def __init__(self, config):
        self.config = config
        
    async def process_document(self, file_path: str, transaction_id: str) -> Dict[str, Any]:
        """
        Preprocess the document:
        1. Convert images to JPEG
        2. Split multipage documents into individual pages
        3. Save each page as JPEG
        """
        try:
            log_with_txn(transaction_id, "PREPROCESSING", f"Starting document preprocessing: {file_path}")
            
            # Create preprocessing directory
            preprocessing_dir = f"{self.config.logs_directory}/{transaction_id}/preprocessing"
            try:
                os.makedirs(preprocessing_dir, exist_ok=True)
                log_with_txn(transaction_id, "PREPROCESSING", f"Created preprocessing directory: {preprocessing_dir}")
            except Exception as e:
                log_with_txn(transaction_id, "PREPROCESSING", f"Failed to create preprocessing directory: {str(e)}", "ERROR")
                raise
            
            file_extension = os.path.splitext(file_path)[1].lower()
            log_with_txn(transaction_id, "PREPROCESSING", f"Detected file extension: {file_extension}")
            page_paths = []
            
            try:
                if file_extension in ['.pdf', '.tiff', '.tif']:
                    # Handle multipage documents
                    log_with_txn(transaction_id, "PREPROCESSING", "Processing multipage document")
                    page_paths = await self._process_multipage_document(
                        file_path, 
                        preprocessing_dir,
                        transaction_id
                    )
                elif file_extension in ['.jpg', '.jpeg', '.png', '.bmp']:
                    # Handle single image
                    log_with_txn(transaction_id, "PREPROCESSING", "Processing single image")
                    page_paths = await self._process_single_image(
                        file_path, 
                        preprocessing_dir,
                        transaction_id
                    )
                else:
                    log_with_txn(transaction_id, "PREPROCESSING", f"Unsupported file format: {file_extension}", "ERROR")
                    raise Exception(f"Unsupported file format: {file_extension}")
            except Exception as e:
                log_with_txn(transaction_id, "PREPROCESSING", f"Document processing failed: {str(e)}", "ERROR")
                raise
            
            log_with_txn(transaction_id, "PREPROCESSING", f"Preprocessing completed successfully. Generated {len(page_paths)} pages")
            
            return {
                "page_paths": page_paths,
                "total_pages": len(page_paths),
                "preprocessing_dir": preprocessing_dir
            }
            
        except Exception as e:
            log_with_txn(transaction_id, "PREPROCESSING", f"Critical error in preprocessing: {str(e)}", "ERROR")
            raise Exception(f"Preprocessing error: {str(e)}")
    
    async def _process_multipage_document(self, file_path: str, output_dir: str, txn_id: str) -> List[str]:
        """Process multipage documents (PDF, TIFF)"""
        file_extension = os.path.splitext(file_path)[1].lower()
        page_paths = []
        
        try:
            if file_extension == '.pdf':
                log_with_txn(txn_id, "PREPROCESSING", "Processing PDF document")
                page_paths = await self._process_pdf(file_path, output_dir, txn_id)
            elif file_extension in ['.tiff', '.tif']:
                log_with_txn(txn_id, "PREPROCESSING", "Processing TIFF document")
                page_paths = await self._process_tiff(file_path, output_dir, txn_id)
            else:
                log_with_txn(txn_id, "PREPROCESSING", f"Unsupported multipage format: {file_extension}", "ERROR")
                raise Exception(f"Unsupported multipage format: {file_extension}")
        except Exception as e:
            log_with_txn(txn_id, "PREPROCESSING", f"Multipage document processing failed: {str(e)}", "ERROR")
            raise
        
        return page_paths
    
    async def _process_pdf(self, pdf_path: str, output_dir: str, txn_id: str) -> List[str]:
        """Convert PDF pages to JPEG images"""
        page_paths = []
        
        try:
            log_with_txn(txn_id, "PREPROCESSING", f"Opening PDF document: {pdf_path}")
            
            # Open PDF
            pdf_document = fitz.open(pdf_path)
            total_pages = len(pdf_document)
            log_with_txn(txn_id, "PREPROCESSING", f"PDF has {total_pages} pages")
            
            for page_num in range(total_pages):
                try:
                    log_with_txn(txn_id, "PREPROCESSING", f"Processing PDF page {page_num + 1}/{total_pages}")
                    
                    # Get page
                    page = pdf_document.load_page(page_num)
                    
                    # Convert to image with high resolution
                    mat = fitz.Matrix(2.0, 2.0)  # 2x zoom for better quality
                    pix = page.get_pixmap(matrix=mat)
                    
                    # Save as JPEG
                    output_path = f"{output_dir}/page_{page_num + 1:03d}.jpg"
                    pix.save(output_path)
                    page_paths.append(output_path)
                    
                    log_with_txn(txn_id, "PREPROCESSING", f"PDF page {page_num + 1} converted successfully: {output_path}")
                    
                except Exception as e:
                    log_with_txn(txn_id, "PREPROCESSING", f"Failed to process PDF page {page_num + 1}: {str(e)}", "ERROR")
                    raise
            
            pdf_document.close()
            log_with_txn(txn_id, "PREPROCESSING", f"PDF processing completed, {len(page_paths)} pages generated")
            
        except Exception as e:
            log_with_txn(txn_id, "PREPROCESSING", f"PDF processing failed: {str(e)}", "ERROR")
            raise Exception(f"PDF processing error: {str(e)}")
        
        return page_paths
    
    async def _process_tiff(self, tiff_path: str, output_dir: str, txn_id: str) -> List[str]:
        """Convert TIFF pages to JPEG images"""
        page_paths = []
        
        try:
            log_with_txn(txn_id, "PREPROCESSING", f"Opening TIFF document: {tiff_path}")
            
            # Open TIFF
            with Image.open(tiff_path) as img:
                # Handle multipage TIFF
                if hasattr(img, 'n_frames') and img.n_frames > 1:
                    log_with_txn(txn_id, "PREPROCESSING", f"TIFF has {img.n_frames} frames")
                    
                    for frame_num in range(img.n_frames):
                        try:
                            log_with_txn(txn_id, "PREPROCESSING", f"Processing TIFF frame {frame_num + 1}/{img.n_frames}")
                            
                            img.seek(frame_num)
                            
                            # Convert to RGB if necessary
                            if img.mode != 'RGB':
                                img = img.convert('RGB')
                            
                            # Save as JPEG
                            output_path = f"{output_dir}/page_{frame_num + 1:03d}.jpg"
                            img.save(output_path, 'JPEG', quality=95)
                            page_paths.append(output_path)
                            
                            log_with_txn(txn_id, "PREPROCESSING", f"TIFF frame {frame_num + 1} converted successfully: {output_path}")
                            
                        except Exception as e:
                            log_with_txn(txn_id, "PREPROCESSING", f"Failed to process TIFF frame {frame_num + 1}: {str(e)}", "ERROR")
                            raise
                else:
                    # Single page TIFF
                    log_with_txn(txn_id, "PREPROCESSING", "Processing single page TIFF")
                    
                    if img.mode != 'RGB':
                        img = img.convert('RGB')
                    
                    output_path = f"{output_dir}/page_001.jpg"
                    img.save(output_path, 'JPEG', quality=95)
                    page_paths.append(output_path)
                    
                    log_with_txn(txn_id, "PREPROCESSING", f"Single TIFF converted successfully: {output_path}")
        
        except Exception as e:
            log_with_txn(txn_id, "PREPROCESSING", f"TIFF processing failed: {str(e)}", "ERROR")
            raise Exception(f"TIFF processing error: {str(e)}")
        
        return page_paths
    
    async def _process_single_image(self, image_path: str, output_dir: str, txn_id: str) -> List[str]:
        """Process single image file"""
        try:
            log_with_txn(txn_id, "PREPROCESSING", f"Processing single image: {image_path}")
            
            with Image.open(image_path) as img:
                # Convert to RGB if necessary
                if img.mode != 'RGB':
                    img = img.convert('RGB')
                    log_with_txn(txn_id, "PREPROCESSING", f"Converted image mode from {img.mode} to RGB")
                
                # Save as JPEG
                output_path = f"{output_dir}/page_001.jpg"
                img.save(output_path, 'JPEG', quality=95)
                
                log_with_txn(txn_id, "PREPROCESSING", f"Single image converted successfully: {output_path}")
                return [output_path]
        
        except Exception as e:
            log_with_txn(txn_id, "PREPROCESSING", f"Single image processing failed: {str(e)}", "ERROR")
            raise Exception(f"Image processing error: {str(e)}")
    
    async def optimize_image(self, image_path: str, max_size: tuple = (1920, 1080), txn_id: str = None) -> str:
        """Optimize image for OCR processing"""
        try:
            if txn_id:
                log_with_txn(txn_id, "PREPROCESSING", f"Optimizing image: {image_path}")
            
            with Image.open(image_path) as img:
                original_size = img.size
                
                # Resize if too large
                if img.size[0] > max_size[0] or img.size[1] > max_size[1]:
                    img.thumbnail(max_size, Image.Resampling.LANCZOS)
                    if txn_id:
                        log_with_txn(txn_id, "PREPROCESSING", f"Resized image from {original_size} to {img.size}")
                
                # Save optimized image
                optimized_path = image_path.replace('.jpg', '_optimized.jpg')
                img.save(optimized_path, 'JPEG', quality=90)
                
                if txn_id:
                    log_with_txn(txn_id, "PREPROCESSING", f"Image optimized successfully: {optimized_path}")
                
                return optimized_path
        
        except Exception as e:
            if txn_id:
                log_with_txn(txn_id, "PREPROCESSING", f"Image optimization failed: {str(e)}", "WARNING")
            return image_path  # Return original if optimization fails 