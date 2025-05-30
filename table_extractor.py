#!/usr/bin/env python3
"""
Document Table Extractor
Extracts table data from scanned images and PDFs using OCR and exports to CSV/Excel.
"""

import argparse
import logging
import os
import sys
import traceback
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import warnings

# Suppress warnings from libraries
warnings.filterwarnings("ignore", category=UserWarning)

try:
    import yaml
    import pandas as pd
    import cv2
    import numpy as np
    from PIL import Image
    import pytesseract
    import pdf2image
    from tabula import read_pdf
except ImportError as e:
    print(f"Missing required dependency: {e}")
    print("Please install required packages using:")
    print("pip install pyyaml pandas opencv-python pillow pytesseract pdf2image tabula-py")
    sys.exit(1)


class DocumentTableExtractor:
    """Main class for extracting table data from scanned documents."""
    
    def __init__(self, config_path: str):
        """Initialize with configuration file."""
        self.config = self._load_config(config_path)
        self._setup_logging()
        self.logger = logging.getLogger(__name__)
        self.extracted_data = []
        
    def _load_config(self, config_path: str) -> Dict:
        """Load and validate YAML configuration."""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = yaml.safe_load(f)
            self._validate_config(config)
            return config
        except FileNotFoundError:
            raise FileNotFoundError(f"Configuration file not found: {config_path}")
        except yaml.YAMLError as e:
            raise ValueError(f"Invalid YAML configuration: {e}")
    
    def _validate_config(self, config: Dict) -> None:
        """Validate configuration structure and required fields."""
        required_sections = ['input', 'output', 'processing', 'table_structure']
        for section in required_sections:
            if section not in config:
                raise ValueError(f"Missing required configuration section: {section}")
        
        # Validate specific required fields
        if 'output_format' not in config['output']:
            raise ValueError("Missing required field: output.output_format")
        
        if config['output']['output_format'] not in ['csv', 'excel']:
            raise ValueError("output_format must be 'csv' or 'excel'")
    
    def _setup_logging(self) -> None:
        """Configure logging based on configuration."""
        log_config = self.config.get('logging', {})
        log_level = getattr(logging, log_config.get('level', 'INFO').upper())
        log_file = log_config.get('file', 'table_extractor.log')
        
        # Configure logging
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(log_file, encoding='utf-8'),
                logging.StreamHandler(sys.stdout)
            ]
        )
    
    def extract_from_folder(self, folder_path: str) -> None:
        """Extract table data from all supported files in folder."""
        folder = Path(folder_path)
        if not folder.exists():
            raise FileNotFoundError(f"Input folder not found: {folder_path}")
        
        supported_extensions = tuple(self.config['input']['file_types'])
        files = [f for f in folder.iterdir() 
                if f.is_file() and f.suffix.lower() in supported_extensions]
        
        if not files:
            self.logger.warning(f"No supported files found in {folder_path}")
            return
        
        self.logger.info(f"Processing {len(files)} files from {folder_path}")
        
        for file_path in files:
            try:
                self.logger.info(f"Processing file: {file_path.name}")
                self._process_file(file_path)
            except Exception as e:
                self.logger.error(f"Failed to process {file_path.name}: {str(e)}")
                if self.config.get('processing', {}).get('stop_on_error', False):
                    raise
                continue
    
    def _process_file(self, file_path: Path) -> None:
        """Process a single file (PDF or image)."""
        if file_path.suffix.lower() == '.pdf':
            self._process_pdf(file_path)
        else:
            self._process_image(file_path)
    
    def _process_pdf(self, file_path: Path) -> None:
        """Extract tables from PDF file."""
        try:
            # Try tabula first for native PDF tables
            if self.config['processing'].get('try_native_pdf_extraction', True):
                try:
                    tables = read_pdf(str(file_path), pages='all', multiple_tables=True)
                    for page_num, table in enumerate(tables, 1):
                        if not table.empty:
                            self._process_table_dataframe(table, str(file_path), page_num)
                            self.logger.info(f"Extracted native table from {file_path.name}, page {page_num}")
                    return
                except Exception as e:
                    self.logger.warning(f"Native PDF extraction failed for {file_path.name}: {e}")
            
            # Fall back to OCR
            images = pdf2image.convert_from_path(str(file_path), 
                                               dpi=self.config['processing']['pdf_dpi'])
            
            for page_num, image in enumerate(images, 1):
                self.logger.debug(f"Processing PDF page {page_num}")
                self._process_image_data(image, str(file_path), page_num)
                
        except Exception as e:
            self.logger.error(f"Error processing PDF {file_path.name}: {str(e)}")
            raise
    
    def _process_image(self, file_path: Path) -> None:
        """Extract table from image file."""
        try:
            image = Image.open(file_path)
            self._process_image_data(image, str(file_path), 1)
        except Exception as e:
            self.logger.error(f"Error processing image {file_path.name}: {str(e)}")
            raise
    
    def _process_image_data(self, image: Image.Image, source_file: str, page_num: int) -> None:
        """Extract table data from image using OCR."""
        # Convert PIL image to OpenCV format
        cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        
        # Preprocess image for better OCR
        processed_image = self._preprocess_image(cv_image)
        
        # Detect table structure
        table_regions = self._detect_table_regions(processed_image)
        
        if not table_regions:
            self.logger.warning(f"No table regions detected in {os.path.basename(source_file)}, page {page_num}")
            return
        
        for table_idx, region in enumerate(table_regions):
            self.logger.debug(f"Processing table {table_idx + 1} in {os.path.basename(source_file)}")
            table_data = self._extract_table_data(processed_image, region, source_file, page_num)
            if table_data:
                self.extracted_data.extend(table_data)
    
    def _preprocess_image(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image for better OCR results."""
        # Convert to grayscale
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        
        # Apply preprocessing based on configuration
        processing_config = self.config.get('processing', {})
        
        if processing_config.get('enhance_contrast', True):
            # Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            gray = clahe.apply(gray)
        
        if processing_config.get('denoise', True):
            # Remove noise
            gray = cv2.medianBlur(gray, 3)
        
        if processing_config.get('sharpen', False):
            # Sharpen image
            kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
            gray = cv2.filter2D(gray, -1, kernel)
        
        # Threshold to binary
        _, binary = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        
        return binary
    
    def _detect_table_regions(self, image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect table regions in the image."""
        # Detect horizontal and vertical lines
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 1))
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40))
        
        horizontal_lines = cv2.morphologyEx(image, cv2.MORPH_OPEN, horizontal_kernel)
        vertical_lines = cv2.morphologyEx(image, cv2.MORPH_OPEN, vertical_kernel)
        
        # Combine lines to detect table structure
        table_mask = cv2.addWeighted(horizontal_lines, 0.5, vertical_lines, 0.5, 0.0)
        
        # Find contours
        contours, _ = cv2.findContours(table_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        # Filter contours by area to find table regions
        min_area = self.config['processing'].get('min_table_area', 10000)
        table_regions = []
        
        for contour in contours:
            area = cv2.contourArea(contour)
            if area > min_area:
                x, y, w, h = cv2.boundingRect(contour)
                table_regions.append((x, y, x + w, y + h))
        
        return table_regions
    
    def _extract_table_data(self, image: np.ndarray, region: Tuple[int, int, int, int], 
                          source_file: str, page_num: int) -> List[Dict]:
        """Extract data from a detected table region."""
        x1, y1, x2, y2 = region
        table_image = image[y1:y2, x1:x2]
        
        # Use Tesseract to extract text with confidence scores
        ocr_config = f"--psm {self.config['processing']['tesseract_psm']} -c tessedit_create_tsv=1"
        
        try:
            # Get OCR data with confidence scores
            ocr_data = pytesseract.image_to_data(table_image, config=ocr_config, output_type=pytesseract.Output.DICT)
            
            # Parse OCR data into table format
            table_data = self._parse_ocr_data(ocr_data, source_file, page_num)
            
            return table_data
            
        except Exception as e:
            self.logger.error(f"OCR failed for table region: {str(e)}")
            return []
    
    def _parse_ocr_data(self, ocr_data: Dict, source_file: str, page_num: int) -> List[Dict]:
        """Parse OCR data into structured table format."""
        # Group text by lines (rows)
        lines = {}
        min_confidence = self.config['processing']['ocr_confidence_threshold']
        
        for i, text in enumerate(ocr_data['text']):
            if text.strip():
                line_num = ocr_data['line_num'][i]
                confidence = ocr_data['conf'][i]
                
                if line_num not in lines:
                    lines[line_num] = []
                
                lines[line_num].append({
                    'text': text.strip(),
                    'confidence': confidence,
                    'x': ocr_data['left'][i]
                })
        
        # Sort lines by line number and words by x-coordinate
        sorted_lines = []
        for line_num in sorted(lines.keys()):
            words = sorted(lines[line_num], key=lambda x: x['x'])
            sorted_lines.append(words)
        
        # Convert to table structure
        table_rows = []
        headers = self._get_headers(sorted_lines)
        
        start_row = 1 if self.config['table_structure'].get('has_headers', True) else 0
        
        for row_idx, line in enumerate(sorted_lines[start_row:], start_row):
            if not line:  # Skip empty lines
                continue
                
            row_data = {}
            
            # Map words to columns
            for col_idx, word_info in enumerate(line):
                if col_idx < len(headers):
                    header = headers[col_idx]
                    confidence = word_info['confidence']
                    
                    # Check if confidence is below threshold
                    if confidence < min_confidence:
                        flagged_text = f"[LOW_CONF:{confidence}%] {word_info['text']}"
                        self.logger.warning(f"Low confidence OCR in {os.path.basename(source_file)}, "
                                          f"page {page_num}, row {row_idx + 1}, column '{header}': "
                                          f"{word_info['text']} ({confidence}% confidence)")
                        row_data[header] = flagged_text
                    else:
                        row_data[header] = word_info['text']
            
            # Add source information if configured
            if self.config['output'].get('include_source_info', False):
                row_data['_source_file'] = os.path.basename(source_file)
                row_data['_source_page'] = page_num
                row_data['_source_row'] = row_idx + 1
            
            # Apply column filtering and reordering
            filtered_row = self._apply_column_rules(row_data)
            if filtered_row:
                table_rows.append(filtered_row)
        
        return table_rows
    
    def _get_headers(self, sorted_lines: List[List[Dict]]) -> List[str]:
        """Get table headers from configuration or detect from first row."""
        table_config = self.config['table_structure']
        
        if 'column_headers' in table_config and table_config['column_headers']:
            return table_config['column_headers']
        
        # Auto-detect headers from first row
        if sorted_lines and table_config.get('has_headers', True):
            headers = [word['text'] for word in sorted_lines[0]]
            self.logger.info(f"Auto-detected headers: {headers}")
            return headers
        
        # Generate generic headers
        max_cols = max(len(line) for line in sorted_lines) if sorted_lines else 0
        return [f"Column_{i+1}" for i in range(max_cols)]
    
    def _apply_column_rules(self, row_data: Dict) -> Dict:
        """Apply column filtering and reordering rules."""
        table_config = self.config['table_structure']
        
        # Apply column filtering
        if 'columns_to_include' in table_config and table_config['columns_to_include']:
            filtered_data = {}
            for col in table_config['columns_to_include']:
                if col in row_data:
                    filtered_data[col] = row_data[col]
                else:
                    filtered_data[col] = ''  # Empty cell for missing columns
            row_data = filtered_data
        
        # Apply column exclusion
        if 'columns_to_exclude' in table_config and table_config['columns_to_exclude']:
            for col in table_config['columns_to_exclude']:
                row_data.pop(col, None)
        
        # Apply column reordering
        if 'column_order' in table_config and table_config['column_order']:
            ordered_data = {}
            for col in table_config['column_order']:
                if col in row_data:
                    ordered_data[col] = row_data[col]
            # Add any remaining columns not in the order list
            for col, value in row_data.items():
                if col not in ordered_data:
                    ordered_data[col] = value
            row_data = ordered_data
        
        return row_data
    
    def _process_table_dataframe(self, df: pd.DataFrame, source_file: str, page_num: int) -> None:
        """Process a pandas DataFrame from native PDF extraction."""
        # Convert DataFrame to list of dictionaries
        records = df.to_dict('records')
        
        for row_idx, record in enumerate(records):
            # Add source information if configured
            if self.config['output'].get('include_source_info', False):
                record['_source_file'] = os.path.basename(source_file)
                record['_source_page'] = page_num
                record['_source_row'] = row_idx + 1
            
            # Apply column rules
            filtered_record = self._apply_column_rules(record)
            if filtered_record:
                self.extracted_data.append(filtered_record)
    
    def save_results(self, output_path: str = None) -> None:
        """Save extracted data to specified format."""
        if not self.extracted_data:
            self.logger.warning("No data extracted to save")
            return
        
        output_config = self.config['output']
        if not output_path:
            output_path = output_config.get('output_file', 'extracted_data')
        
        # Create DataFrame
        df = pd.DataFrame(self.extracted_data)
        
        # Save based on format
        if output_config['output_format'] == 'csv':
            output_file = f"{output_path}.csv"
            df.to_csv(output_file, index=False, encoding='utf-8')
        else:  # excel
            output_file = f"{output_path}.xlsx"
            df.to_excel(output_file, index=False, engine='openpyxl')
        
        self.logger.info(f"Saved {len(self.extracted_data)} records to {output_file}")
        print(f"Results saved to: {output_file}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(description='Extract table data from scanned documents')
    parser.add_argument('folder', help='Folder containing images and PDFs to process')
    parser.add_argument('-c', '--config', default='config.yaml', 
                       help='Configuration file path (default: config.yaml)')
    parser.add_argument('-o', '--output', help='Output file path (without extension)')
    
    args = parser.parse_args()
    
    try:
        # Initialize extractor
        extractor = DocumentTableExtractor(args.config)
        
        # Process files
        extractor.extract_from_folder(args.folder)
        
        # Save results
        extractor.save_results(args.output)
        
    except Exception as e:
        print(f"Error: {str(e)}", file=sys.stderr)
        logging.error(f"Application error: {str(e)}")
        logging.error(traceback.format_exc())
        sys.exit(1)


if __name__ == '__main__':
    main()