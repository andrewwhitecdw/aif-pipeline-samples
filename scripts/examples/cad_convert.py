# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Simple CAD to USD Converter - Single File Example

This script converts a single CAD file to USD format using the Omniverse Kit's converters.

Usage:
    python cad_convert.py <input_file> <output_file> <spec_path>

Arguments:
    <input_file>     Path to input CAD file
    <output_file>    Path to output USD file
    <spec_path>      Path to the converter specification JSON

Example:
    python cad_convert.py "input.jt" "output.usdc" "spec.json"
"""

import sys
import subprocess
from pathlib import Path
import os

# Path to Kit installation
RELEASE_DIR = "D:/build/109.0/kit-app-template/_build/windows-x86_64/release"
KIT_PATH = f"{RELEASE_DIR}/kit/kit.exe"
CAD_VERSION = "507.1.3+109.0.0.u81f"
JT_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/jt_main.py"
DGN_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/dgn_main.py"
HOOPS_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/hoops_main.py"


def get_converter_info(file_ext):
    """Determine which converter to use based on file extension."""
    if file_ext == '.jt':
        return JT_CONVERTER_PATH, 'omni.kit.converter.jt_core', 'JT'
    elif file_ext == '.dgn':
        return DGN_CONVERTER_PATH, 'omni.kit.converter.dgn_core', 'DGN'
    else:
        return HOOPS_CONVERTER_PATH, 'omni.kit.converter.hoops_core', 'HOOPS'


def convert_cad_file(input_file, output_file, spec_path):
    """Convert a single CAD file to USD."""
    
    # Validate input file exists
    if not os.path.exists(input_file):
        print(f"Error: Input file does not exist: {input_file}")
        return False
    
    # Validate spec file exists
    if not os.path.exists(spec_path):
        print(f"Error: Spec file does not exist: {spec_path}")
        return False
    
    # Create output directory if it doesn't exist
    output_dir = os.path.dirname(output_file)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)
    
    # Get file extension
    file_ext = Path(input_file).suffix.lower()
    
    # Get converter info
    converter_path, converter_flag, converter_type = get_converter_info(file_ext)
    
    print(f"Converting: {input_file}")
    print(f"Output: {output_file}")
    print(f"Using {converter_type} converter")
    
    # Create log file path
    log_path = str(output_file) + ".kit.log"
    
    # Build Kit command
    command = (
        f'{KIT_PATH} '
        f'--allow-root '
        f'--enable {converter_flag} '
        f'--exec '
        f'--/app/fastShutdown=1 '
        f'--/log/file="{log_path}" '
        f'--/log/fileLogLevel=1 '
        f'"{converter_path} '
        f'--input-path \\"{input_file}\\" '
        f'--output-path \\"{output_file}\\" '
        f'--config-path \\"{spec_path}\\""'
    )
    
    print(f"\nRunning conversion...")
    print(f"Log file: {log_path}")
    
    # Run the conversion
    try:
        # Open log file to capture stdout/stderr alongside Kit's internal logging
        with open(log_path, 'w', encoding='utf-8') as log_file:
            result = subprocess.run(
                command,
                shell=True,
                stdout=log_file,
                stderr=log_file
            )
        
        if result.returncode == 0:
            print(f"[OK] Conversion completed successfully!")
            print(f"  Output: {output_file}")
            print(f"  Log: {log_path}")
            return True
        else:
            print(f"[FAIL] Conversion failed with return code: {result.returncode}")
            print(f"  Check log file for details: {log_path}")
            return False
            
    except Exception as e:
        print(f"[FAIL] Error running conversion: {e}")
        return False


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python cad_convert.py <input_file> <output_file> <spec_path>")
        print("\nExample:")
        print('  python cad_convert.py "input.jt" "output.usdc" "spec.json"')
        sys.exit(1)
    
    input_file = sys.argv[1]
    output_file = sys.argv[2]
    spec_path = sys.argv[3]
    
    success = convert_cad_file(input_file, output_file, spec_path)
    sys.exit(0 if success else 1)

