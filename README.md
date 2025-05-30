# Document Table Extractor - Setup and Usage Guide

## Overview

This tool automatically extracts table data from scanned documents (images and PDFs) using OCR technology. It can process handwritten or printed tables and export the data to CSV or Excel format with configurable column filtering, reordering, and confidence-based quality control.

## System Requirements

### Python Requirements
- Python 3.7 or higher
- Required Python packages (see installation below)

### External Dependencies

#### Windows
1. **Tesseract OCR**
   - Download from: https://github.com/UB-Mannheim/tesseract/wiki
   - Install the latest version (e.g., tesseract-ocr-w64-setup-v5.3.0.20221214.exe)
   - Add Tesseract to your PATH environment variable
   - Default installation path: `C:\Program Files\Tesseract-OCR`

2. **Poppler** (for PDF processing)
   - Download from: https://github.com/oschwartz10612/poppler-windows/releases
   - Extract to a folder (e.g., `C:\poppler`)
   - Add the `bin` folder to your PATH (e.g., `C:\poppler\bin`)

3. **Java** (for tabula PDF processing)
   - Download and install Java JRE/JDK from: https://www.oracle.com/java/technologies/downloads/
   - Or install OpenJDK from: https://openjdk.org/

#### macOS
```bash
# Install Homebrew if not already installed
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

# Install dependencies
brew install tesseract
brew install poppler
brew install openjdk
```

#### Linux (Ubuntu/Debian)
```bash
sudo apt update
sudo apt install tesseract-ocr
sudo apt install poppler-utils
sudo apt install default-jdk
```

#### Linux (CentOS/RHEL/Fedora)
```bash
sudo yum install tesseract
sudo yum install poppler-utils
sudo yum install java-1.8.0-openjdk
```

## Installation

### 1. Clone or Download the Script
Save the `table_extractor.py` script and `config.yaml` files to your desired directory.

### 2. Install Python Dependencies
Create a virtual environment (recommended):
```bash
python -m venv table_extractor_env
source table_extractor_env/bin/activate  # Linux/macOS
# or
table_extractor_env\Scripts\activate     # Windows
```

Install required packages:
```bash
pip install pyyaml pandas opencv-python pillow pytesseract pdf2image tabula-py openpyxl
```

### 3. Verify Installation
Test that all dependencies are working:
```bash
python -c "import pytesseract; print('Tesseract version:', pytesseract.get_tesseract_version())"
python -c "import pdf2image; print('pdf2image installed successfully')"
python -c "import tabula; print('tabula-py installed successfully')"
```

## Configuration

### YAML Configuration File
The tool uses a YAML configuration file (`config.yaml`) to control all aspects of processing. The configuration is divided into logical sections:

#### Input Settings
- Specify which file types to process
- Currently supports: PDF, PNG, JPG, JPEG, TIFF, BMP

#### Output Settings
- Choose between CSV or Excel output format
- Configure output filename
- Enable/disable source traceability information

#### Processing Settings
- OCR confidence threshold for quality control
- Image preprocessing options
- PDF processing parameters
- Error handling behavior

#### Table Structure Configuration
- Define column headers
- Specify columns to include/exclude
- Set column ordering
- Configure header detection

### Sample Configurations

#### Basic Configuration (Default)
```yaml
output:
  output_format: 'excel'
  include_source_info: true

processing:
  ocr_confidence_threshold: 70

table_structure:
  has_headers: true
```

#### High-Accuracy Configuration
```yaml
processing:
  ocr_confidence_threshold: 85
  pdf_dpi: 400
  enhance_contrast: true
  denoise: true
  tesseract_psm: 6

table_structure:
  has_headers: true
  column_headers:
    - 'ID'
    - 'Name'
    - 'Value'
    - 'Date'
```

#### Custom Column Processing
```yaml
table_structure:
  has_headers: true
  columns_to_include:
    - 'Employee ID'
    - 'Name'
    - 'Department'
    - 'Salary'
  column_order:
    - 'Name'
    - 'Employee ID'
    - 'Department' 
    - 'Salary'
  columns_to_exclude:
    - 'Internal Notes'
```

## Usage

### Basic Usage
```bash
python table_extractor.py /path/to/document/folder
```

### Advanced Usage
```bash
# Use custom configuration file
python table_extractor.py /path/to/documents -c custom_config.yaml

# Specify output file name
python table_extractor.py /path/to/documents -o my_extracted_data

# Both custom config and output
python table_extractor.py /path/to/documents -c config.yaml -o results
```

### Command Line Arguments
- `folder`: Path to folder containing images and PDFs (required)
- `-c, --config`: Path to YAML configuration file (default: config.yaml)
- `-o, --output`: Output file path without extension (default: from config file)

### Example Workflow
1. Place your scanned documents in a folder (e.g., `./documents/`)
2. Configure the YAML file for your specific table format
3. Run the extraction:
   ```bash
   python table_extractor.py ./documents/ -c config.yaml -o extracted_data
   ```
4. Review the output file and log file for any issues
5. Check flagged low-confidence cells in the results

## Output Format

### Data Output
The tool generates either CSV or Excel files containing the extracted table data. Each row represents one row from the source tables.

### Quality Indicators
- Low confidence OCR results are flagged with `[LOW_CONF:XX%] text`
- Source information (if enabled) includes filename, page number, and row number
- Log file contains detailed processing information and warnings

### Example Output Structure
```
Employee ID | Name        | Department | Salary | _source_file | _source_page
101         | John Smith  | Sales      | 50000  | form1.pdf    | 1
102         | [LOW_CONF:65%] Jane Doe | IT | 60000 | form1.pdf | 1
103         | Bob Johnson | Marketing  | 55000  | form2.pdf    | 1
```

## Troubleshooting

### Common Issues

#### 1. "Tesseract not found" Error
**Windows:**
- Ensure Tesseract is installed and added to PATH
- Or specify path manually:
  ```python
  import pytesseract
  pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'
  ```

**Linux/macOS:**
```bash
which tesseract  # Should return path to tesseract
sudo apt install tesseract-ocr  # Ubuntu/Debian
brew install tesseract  # macOS
```

#### 2. "Poppler not found" Error
**Windows:**
- Download Poppler utilities and add to PATH
- Or install via conda: `conda install poppler`

**Linux/macOS:**
```bash
sudo apt install poppler-utils  # Ubuntu/Debian
brew install poppler  # macOS
```

#### 3. Java-related Errors (for PDF processing)
- Install Java JRE/JDK
- Verify installation: `java -version`
- Set JAVA_HOME environment variable if needed

#### 4. Poor OCR Results
- Increase `pdf_dpi` in configuration (try 400-600)
- Enable image preprocessing options:
  ```yaml
  processing:
    enhance_contrast: true
    denoise: true
    sharpen: true
  ```
- Lower `ocr_confidence_threshold` to see more results
- Try different `tesseract_psm` values (6, 7, 8, 13)

#### 5. No Tables Detected
- Check `min_table_area` setting (try lower values)
- Verify images have clear table structure with lines
- Review log file for detection details
- Try manual table region specification (future enhancement)

#### 6. Memory Issues with Large Files
- Process files in smaller batches
- Reduce `pdf_dpi` setting
- Close other applications to free memory

### Log File Analysis
Check the log file (`table_extractor.log`) for detailed information:
- File processing status
- OCR confidence warnings
- Table detection results
- Error messages and stack traces

### Performance Optimization

#### For Speed
```yaml
processing:
  pdf_dpi: 200
  ocr_confidence_threshold: 50
  enhance_contrast: false
  denoise: false
  try_native_pdf_extraction: true
```

#### For Accuracy
```yaml
processing:
  pdf_dpi: 400
  ocr_confidence_threshold: 80
  enhance_contrast: true
  denoise: true
  sharpen: true
  tesseract_psm: 6
```

## Advanced Configuration

### Custom Table Templates
For recurring document types, create specific configuration files:

```bash
# Employee forms
python table_extractor.py ./hr_forms/ -c employee_config.yaml

# Inventory sheets  
python table_extractor.py ./inventory/ -c inventory_config.yaml

# Financial reports
python table_extractor.py ./finance/ -c finance_config.yaml
```

### Batch Processing
```bash
#!/bin/bash
# Process multiple folders
folders=("folder1" "folder2" "folder3")
for folder in "${folders[@]}"; do
    python table_extractor.py "$folder" -c config.yaml -o "results_$(basename $folder)"
done
```

### Integration with Other Tools
The output CSV/Excel files can be easily imported into:
- Database systems (MySQL, PostgreSQL, etc.)
- Business intelligence tools (Tableau, Power BI)
- Accounting software (QuickBooks, Sage)
- CRM systems (Salesforce, HubSpot)
- Custom applications via pandas/Python

## Limitations and Considerations

### Current Limitations
- Handwritten text may have lower accuracy than printed text
- Complex table layouts may not be detected correctly
- Rotated or skewed documents may need preprocessing
- Very small text may be difficult to recognize
- Tables without clear borders may not be detected

### Best Practices
- Ensure documents are scanned at high resolution (300+ DPI)
- Use consistent document orientation
- Maintain clear table structures with visible lines
- Test with sample documents before processing large batches
- Review confidence-flagged cells manually
- Keep backup copies of original documents

### Data Privacy and Security
- The tool processes documents locally (no cloud services)
- Sensitive data remains on your system
- Consider encryption for stored results
- Implement access controls for document folders
- Regular backup of configuration and results

## Support and Contributions

### Getting Help
1. Check the log file for detailed error information
2. Review this documentation for common issues
3. Verify all dependencies are properly installed
4. Test with simple documents first

### Future Enhancements
Potential improvements for future versions:
- GUI interface for easier configuration
- Support for more image formats
- Advanced table detection algorithms
- Machine learning-based text recognition
- Automated document rotation correction
- Support for multi-language OCR
- Integration with cloud storage services

## Version History

### v1.0 (Current)
- Initial release with basic OCR and table extraction
- YAML configuration system
- CSV/Excel output support
- Confidence-based quality control
- Comprehensive logging and error handling