# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
JT, DGN, and Other CAD to USD Converter Script

This script converts JT, DGN, and other CAD files to USD format using the Omniverse Kit's converters.
It facilitates the integration of CAD data into USD-based workflows, ensuring compatibility
with Omniverse applications and automating the conversion process for both single files and large datasets.

Features:
- Single file and directory conversion modes
- High-performance concurrent processing for directories (default: 64 concurrent processes)
- Real-time progress tracking with detailed time statistics
- Automatic output directory creation
- Comprehensive error handling with detailed error messages
- Time tracking per file and overall statistics
- Support for JT, DGN, and other CAD file formats using Hoops converter
- CAD extension preservation to prevent naming conflicts (e.g., file_prt.usdc, file_asm.usdc)
- Detailed log analysis with crash detection and input file extraction from crash logs

Usage:
    Single file:  python cad_convert.py <input_file> <output_file> <spec_path> [options]
    Directory:    python cad_convert.py <input_dir> <output_dir> <spec_path> [options]

Arguments:
    <input_file/dir> Input CAD file or directory containing CAD files.
    <output_file/dir> Output USD file (.usd/.usdc/.usda) or directory for converted files.
    <spec_path>      Path to the converter specification JSON.

Options:
    --num_concurrent Number of concurrent conversion processes for directory mode (default: 64).
    --timeout        Timeout per file in seconds (default: 7200).
    --skip_existing  Skip files that already have converted output files (directory mode only).
    --kit_path       Path to Kit executable (optional, overrides default).
    --release_dir    Path to Kit release directory (optional, overrides default).
    --cad_version    CAD converter version (optional, overrides default).

Examples:
    Single file (with defaults):
        python cad_convert.py "input/assembly.asm.1" "output/assembly.usdc" "spec.json"
    
    Single file (with custom Kit path):
        python cad_convert.py "input/assembly.asm.1" "output/assembly.usdc" "spec.json" \
            --kit_path "D:/custom/kit.exe"
    
    Directory (with defaults):
        python cad_convert.py "C:/input/CAD_Files" "C:/output/Converted" "spec.json" \
            --num_concurrent 64 --timeout 10800
    
    Directory (with custom paths):
        python cad_convert.py "C:/input/CAD_Files" "C:/output/Converted" "spec.json" \
            --release_dir "D:/kit/release" \
            --cad_version "507.1.3+109.0.0.u81f" \
            --num_concurrent 32

Output Naming (Directory Mode):
    Input files with the same base name but different extensions are preserved:
    - assembly.prt.1 -> assembly.prt.usdc
    - assembly.asm.1 -> assembly.asm.usdc

The optimizer preset is specified within the specification JSON file, not as a separate command-line argument.
"""

import asyncio
import argparse
from pathlib import Path
import os
from tqdm import tqdm
import time
import re
from collections import defaultdict

# Default paths (can be overridden via command-line arguments)
DEFAULT_RELEASE_DIR = "D:/build/109.0/kit-app-template/_build/windows-x86_64/release"
DEFAULT_CAD_VERSION = "507.1.3+109.0.0.u81f"
# DEFAULT_CAD_VERSION = "507.0.2+108.0.0.u81f"  # Kit 108.0

# Default timeout value in seconds (2 hours)
DEFAULT_TIMEOUT = 7200

# Global variables (set from args in main)
RELEASE_DIR = None
KIT_PATH = None
CAD_VERSION = None
JT_CONVERTER_PATH = None
DGN_CONVERTER_PATH = None
HOOPS_CONVERTER_PATH = None

def format_time(seconds):
    """Format time in seconds to a human-readable string."""
    hours, rem = divmod(seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{int(hours)}h {int(minutes)}m {int(seconds)}s"

def ensure_output_dir(output_file):
    """Ensure the output directory exists."""
    output_dir = os.path.dirname(output_file)
    os.makedirs(output_dir, exist_ok=True)

def get_cad_extension(file_path):
    """
    Extract the CAD extension from a file path, handling version numbers.
    Examples:
        file.prt -> .prt
        file.prt.1 -> .prt
        file.jt.123 -> .jt
    """
    name = file_path.name
    parts = name.split('.')
    
    # If the last part is a number (version), check the second-to-last part
    if len(parts) >= 2 and parts[-1].isdigit():
        return f".{parts[-2].lower()}"
    else:
        return file_path.suffix.lower()

async def log_timeout_file(timeout_log_path, input_file, elapsed_time, lock):
    """Log a timed-out file to the timeout log file."""
    time_str = format_time(elapsed_time)
    async with lock:  # Ensure thread-safe writing
        with open(timeout_log_path, 'a', encoding='utf-8') as f:
            f.write(f"{input_file} (Time taken: {time_str})\n")

async def log_conversion(conversion_log_path, input_file, output_file, elapsed_time, status, converter_type, lock):
    """Log a conversion result with time, status, and converter version."""
    time_str = format_time(elapsed_time)
    async with lock:  # Ensure thread-safe writing
        with open(conversion_log_path, 'a', encoding='utf-8') as f:
            f.write(f"{status}\t{input_file}\t{output_file}\t{time_str}\t{converter_type}\t{CAD_VERSION}\n")

def check_kit_log_status(log_path, output_usd_path=None):
    """
    Check the Kit log file to determine the actual conversion status.
    Returns tuple: (status: str, error_code: int or None, error_message: str or None)
    
    Args:
        log_path: Path to the .kit.log file
        output_usd_path: Optional path to the output USD file (for existence check)
    """
    # Patterns for different converters - all use similar *end*CODE* format
    END_STATUS_PATTERNS = [
        re.compile(r'\[omni\.converter\.hoops_progress\]\*end\*(-?\d+)\*'),  # HOOPS converter
        re.compile(r'\[omni\.converter\.jtk_progress\]\*end\*(-?\d+)\*'),    # JT converter
        re.compile(r'\[omni\.converter\.dgn_progress\]\*end\*(-?\d+)\*'),    # DGN converter
        re.compile(r'\[omni\.kit\.converter\.[^\]]+\]\*end\*(-?\d+)\*'),     # Generic Kit converter
        re.compile(r'\*end\*(-?\d+)\*'),  # Fallback: any *end*CODE* pattern
    ]
    # Success indicators (generic patterns that indicate successful completion)
    SUCCESS_INDICATORS = [
        'Stage saved successfully',
        'Conversion completed',
        'Export completed',
        'Total Meshes in USD =',
    ]
    ERROR_MSG_PATTERN = re.compile(r'\[Error\].{0,500}?Error Code (-?\d+) \(([^)]+)\)')
    CRASH_INDICATORS = [
        'EXCEPTION:',
        'Segmentation fault',
        'Access violation',
        'Fatal error',
        'Unhandled exception',
    ]
    
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
            content = f.read()
        
        error_code = None
        error_message = None
        has_success_indicator = False
        has_crash_indicator = False
        
        # Check for explicit error messages
        for line in content.splitlines():
            if '[Error]' in line:
                error_match = ERROR_MSG_PATTERN.search(line)
                if error_match:
                    error_code = int(error_match.group(1))
                    error_message = error_match.group(2)
        
        # Check for crash indicators
        for indicator in CRASH_INDICATORS:
            if indicator in content:
                has_crash_indicator = True
                break
        
        # Check the end status patterns (most definitive)
        for pattern in END_STATUS_PATTERNS:
            match = pattern.search(content)
            if match:
                end_code = int(match.group(1))
                if end_code == 0 and error_code is None:
                    return ('SUCCESS', None, None)
                else:
                    final_error_code = end_code if end_code != 0 else error_code
                    return ('FAILED', final_error_code, error_message)
        
        # Check for success indicators
        for indicator in SUCCESS_INDICATORS:
            if indicator in content:
                has_success_indicator = True
                break
        
        # If we have success indicators and no errors, consider it successful
        if has_success_indicator and error_code is None and not has_crash_indicator:
            return ('SUCCESS', None, None)
        
        # Check if output USD file exists and has content (fallback check)
        if output_usd_path:
            output_path = Path(output_usd_path)
            if output_path.exists() and output_path.stat().st_size > 0:
                # Output file exists - if no errors found, consider it success
                if error_code is None and not has_crash_indicator:
                    return ('SUCCESS', None, None)
        
        # If there's a crash indicator, it's a crash
        if has_crash_indicator:
            return ('CRASH', None, 'Crash detected in log')
        
        # If there's an error code but no end status, it's a failure
        if error_code is not None:
            return ('FAILED', error_code, error_message)
        
        # Only mark as UNKNOWN if we really can't determine status
        return ('UNKNOWN', None, None)
    
    except Exception as e:
        return ('UNKNOWN', None, f'Failed to read log: {str(e)}')

async def convert_file(input_file, output_file, spec_path, semaphore, timeout, timeout_log_path, timeout_lock, conversion_log_path, conversion_log_lock):
    """Run the conversion for a single file asynchronously."""
    async with semaphore:  # Acquire semaphore before starting conversion
        ensure_output_dir(output_file)
        start_time = time.time()
        
        # Determine converter based on file extension (handling version numbers)
        file_ext = get_cad_extension(input_file)
        if file_ext == '.jt':
            converter_path = JT_CONVERTER_PATH
            converter_flag = 'omni.kit.converter.jt_core'
            converter_type = 'JT'
        elif file_ext == '.dgn':
            converter_path = DGN_CONVERTER_PATH
            converter_flag = 'omni.kit.converter.dgn_core'
            converter_type = 'DGN'
        else:
            # Use Hoops converter for all other file types
            converter_path = HOOPS_CONVERTER_PATH
            converter_flag = 'omni.kit.converter.hoops_core'
            converter_type = 'HOOPS'
            # print(f"Using Hoops converter for file type: {file_ext}")
        
        # Create log file path for this conversion
        log_path = str(output_file) + ".kit.log"
        
        # Build Kit command with log file
        # Flags optimized for batch/headless processing based on NVIDIA best practices
        # Note: On Windows, we need to escape inner quotes for shell parsing
        # The converter script arguments need proper escaping within the --exec string
        exec_script = f'"{converter_path}" --input-path "{input_file}" --output-path "{output_file}" --config-path "{spec_path}"'
        command = [
            KIT_PATH,
            '--allow-root',                                # CI/container compatibility
            '--no-window',                                 # Headless mode
            '--enable', converter_flag,
            # Batch processing optimizations
            '--/app/fastShutdown=1',                       # Clean batch shutdown
            '--/app/file/ignoreUnsavedOnExit=true',        # Don't prompt for unsaved files
            '--/app/content/emptyStageOnStart=false',      # Don't create empty stage
            '--/crashreporter/gatherUserStory=0',          # Faster crash handling
            # Logging configuration (quote path to handle spaces)
            f'--/log/file="{log_path}"',
            '--/log/fileLogLevel=1',
            '--/log/flushStandardStreamOutput=1',          # Flush output immediately
            # Execute converter script
            '--exec', exec_script
        ]

        # Open log file to capture stdout/stderr alongside Kit's internal logging
        log_file = open(log_path, 'w', encoding='utf-8')
        try:
            # Use subprocess_exec (not shell) for proper argument handling on Windows
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=log_file,
                stderr=log_file
            )
            
            # Wait for the process with a timeout
            await asyncio.wait_for(process.wait(), timeout=timeout)
            
            elapsed_time = time.time() - start_time
            time_str = format_time(elapsed_time)
            
            # Close log file so we can read it
            log_file.close()
            
            # Properly close subprocess transports to avoid "unclosed transport" warnings on Windows
            if hasattr(process, '_transport') and process._transport:
                process._transport.close()
            
            # Check the actual Kit log to determine real conversion status
            # (Kit may return exit code 0 even when conversion fails internally)
            actual_status, error_code, error_message = check_kit_log_status(log_path)
            
            if actual_status == 'SUCCESS':
                # Success - details logged to conversion_log.txt
                await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "SUCCESS", converter_type, conversion_log_lock)
                return True
            elif actual_status == 'FAILED':
                # Failed - details logged to conversion_log.txt
                await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "FAILED", converter_type, conversion_log_lock)
                return False
            elif actual_status == 'CRASH':
                # Crash - details logged to conversion_log.txt
                await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "CRASH", converter_type, conversion_log_lock)
                return False
            else:
                # Unknown status - fall back to process return code
                if process.returncode != 0:
                    await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "FAILED", converter_type, conversion_log_lock)
                    return False
                else:
                    await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "UNKNOWN", converter_type, conversion_log_lock)
                    return True
                
        except asyncio.TimeoutError:
            # Timeout occurred - terminate the process
            elapsed_time = time.time() - start_time
            
            try:
                process.kill()
                await process.wait()
            except:
                pass  # Process may already be terminated
            
            # Close log file
            try:
                log_file.close()
            except:
                pass
            
            # Log the timeout - details logged to timeout log and conversion_log.txt
            await log_timeout_file(timeout_log_path, input_file, elapsed_time, timeout_lock)
            await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "TIMEOUT", converter_type, conversion_log_lock)
            return False
        except Exception as e:
            # Unexpected error during conversion
            elapsed_time = time.time() - start_time
            
            # Close log file
            try:
                log_file.close()
            except:
                pass
            
            # Error logged to conversion_log.txt
            await log_conversion(conversion_log_path, input_file, output_file, elapsed_time, "ERROR", converter_type, conversion_log_lock)
            return False

def get_output_path(input_file, input_dir, output_dir):
    """
    Generate output path for converted file, handling version numbers and preserving CAD extension.
    Examples:
        input: /in/file.prt -> output: /out/file.prt.usdc
        input: /in/file.prt.1 -> output: /out/file.prt.usdc
        input: /in/file.asm.2 -> output: /out/file.asm.usdc
    """
    # Get the relative path from input_dir
    rel_path = input_file.relative_to(input_dir)
    
    # Extract the CAD extension (handling version numbers)
    name = rel_path.name
    parts = name.split('.')
    
    if len(parts) >= 2 and parts[-1].isdigit():
        # Has version number: file.ext.version
        cad_ext = parts[-2]
        base_name = '.'.join(parts[:-2])
    else:
        # No version number: file.ext
        cad_ext = parts[-1]
        base_name = '.'.join(parts[:-1])
    
    # Create output path with CAD extension preserved as suffix
    output_rel_path = rel_path.parent / f"{base_name}.{cad_ext}.usdc"
    return output_dir / output_rel_path

async def process_files(input_files, input_dir, output_dir, spec_path, num_concurrent, timeout, skip_existing, pbar, timeout_log_path, timeout_lock, conversion_log_path, conversion_log_lock):
    """Process files with controlled concurrency using a semaphore."""
    semaphore = asyncio.Semaphore(num_concurrent)
    tasks = []
    output_files = []
    skipped_count = 0
    
    for input_file in input_files:
        output_file = get_output_path(input_file, Path(input_dir), Path(output_dir))
        
        # Check for duplicate output names
        if output_file in output_files:
            pbar.write(f"WARNING: Duplicate output name {output_file} for input {input_file}")
        output_files.append(output_file)
        
        # Skip existing files if requested
        if skip_existing and os.path.exists(output_file):
            pbar.write(f"Skipping existing file: {output_file}")
            pbar.update(1)  # Update progress bar for skipped file
            skipped_count += 1
            continue
        
        task = asyncio.create_task(convert_file(input_file, output_file, spec_path, semaphore, timeout, timeout_log_path, timeout_lock, conversion_log_path, conversion_log_lock))
        task.add_done_callback(lambda _: pbar.update(1))  # Update progress bar when task completes
        tasks.append(task)
    
    await asyncio.gather(*tasks)
    return skipped_count

def is_valid_cad_file(file_path, cad_extensions):
    """
    Check if a file is a valid CAD file, handling version numbers.
    Returns True if the file matches a CAD extension, with or without version number.
    Examples:
        file.prt -> True (if .prt is in cad_extensions)
        file.prt.1 -> True (if .prt is in cad_extensions)
        file.txt -> False
        file.prt.txt -> False
    """
    name = file_path.name
    parts = name.split('.')
    
    # Check if last part is a version number
    if len(parts) >= 2 and parts[-1].isdigit():
        # Check if the second-to-last part is a CAD extension
        ext = f".{parts[-2].lower()}"
        return ext in cad_extensions
    else:
        # Normal case: check if the file extension is a CAD extension
        return file_path.suffix.lower() in cad_extensions

def analyze_kit_logs(output_dir):
    """
    Analyze all Kit log files in the output directory and generate a summary report.
    Returns a dictionary with analysis results.
    """
    output_path = Path(output_dir)
    log_files = list(output_path.rglob('*.kit.log'))
    
    if not log_files:
        return None
    
    # Regex patterns for log parsing
    ERROR_MSG_PATTERN = re.compile(r'\[Error\].{0,500}?Error Code (-?\d+) \(([^)]+)\)')
    # Multiple patterns to match different converters
    END_STATUS_PATTERNS = [
        re.compile(r'\[omni\.converter\.hoops_progress\]\*end\*(-?\d+)\*'),  # HOOPS converter
        re.compile(r'\[omni\.converter\.jtk_progress\]\*end\*(-?\d+)\*'),    # JT converter
        re.compile(r'\[omni\.converter\.dgn_progress\]\*end\*(-?\d+)\*'),    # DGN converter
        re.compile(r'\[omni\.kit\.converter\.[^\]]+\]\*end\*(-?\d+)\*'),     # Generic Kit converter
        re.compile(r'\*end\*(-?\d+)\*'),  # Fallback: any *end*CODE* pattern
    ]
    MESH_COUNT_PATTERN = re.compile(r'Total Meshes in USD = (\d+)')
    TRIANGLE_COUNT_PATTERN = re.compile(r'Total Triangles in USD = (\d+)')
    INPUT_FILE_PATTERN = re.compile(r'Input file: (.+)$')
    # Pattern to extract input file from command line (for crashes where Input file: is not present)
    COMMANDLINE_INPUT_PATTERN = re.compile(r'--input-path\s+"([^"]+)"')
    # Success indicators (generic patterns that indicate successful completion)
    SUCCESS_INDICATORS = [
        'Stage saved successfully',
        'Conversion completed',
        'Export completed',
    ]
    # Crash indicators
    CRASH_INDICATORS = [
        'EXCEPTION:',
        'Segmentation fault',
        'Access violation',
        'Fatal error',
        'Unhandled exception',
    ]
    
    results = {
        'total_logs': len(log_files),
        'successful': 0,
        'failed': 0,
        'empty_geometry': 0,
        'crashes': 0,
        'unknown': 0,
        'total_meshes': 0,
        'total_triangles': 0,
        'error_summary': defaultdict(int),
        'failed_files': [],
        'empty_files': [],
        'crash_files': [],
        'unknown_files': [],
    }
    
    for log_path in log_files:
        try:
            with open(log_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                lines = content.splitlines()
            
            status = 'UNKNOWN'
            error_code = None
            error_message = None
            mesh_count = 0
            triangle_count = 0
            mesh_count_found = False  # Track if mesh count was explicitly reported
            input_file = None
            has_success_indicator = False
            has_crash_indicator = False
            
            # Parse log file
            for line in lines:
                # Input file (from normal converter output)
                match = INPUT_FILE_PATTERN.search(line)
                if match:
                    input_file = match.group(1)
                
                # Input file (from command line in crash logs)
                if not input_file:
                    match = COMMANDLINE_INPUT_PATTERN.search(line)
                    if match:
                        input_file = match.group(1)
                
                # Mesh and triangle counts
                match = MESH_COUNT_PATTERN.search(line)
                if match:
                    mesh_count = int(match.group(1))
                    mesh_count_found = True
                
                match = TRIANGLE_COUNT_PATTERN.search(line)
                if match:
                    triangle_count = int(match.group(1))
                
                # Error messages
                if '[Error]' in line:
                    error_match = ERROR_MSG_PATTERN.search(line)
                    if error_match:
                        error_code = int(error_match.group(1))
                        error_message = error_match.group(2)
                
                # End status (definitive success/fail indicator) - try all patterns
                for pattern in END_STATUS_PATTERNS:
                    match = pattern.search(line)
                    if match:
                        end_code = int(match.group(1))
                        if end_code == 0:
                            status = 'SUCCESS'
                        else:
                            status = 'FAILED'
                            error_code = end_code
                        break
            
            # Check for success indicators
            for indicator in SUCCESS_INDICATORS:
                if indicator in content:
                    has_success_indicator = True
                    break
            
            # Check for crash indicators
            for indicator in CRASH_INDICATORS:
                if indicator in content:
                    has_crash_indicator = True
                    break
            
            # If mesh count is found, that's a success indicator too
            if mesh_count > 0:
                has_success_indicator = True
            
            # Determine final status if still unknown
            if status == 'UNKNOWN':
                if has_crash_indicator:
                    status = 'CRASH'
                elif has_success_indicator and error_code is None:
                    status = 'SUCCESS'
                elif error_code is not None:
                    status = 'FAILED'
                else:
                    # Check if output USD file exists (log path minus .kit.log)
                    usd_path = Path(str(log_path).replace('.kit.log', ''))
                    if usd_path.exists() and usd_path.stat().st_size > 0:
                        status = 'SUCCESS'
                    # Keep as UNKNOWN if we can't determine
            
            # Categorize results
            if status == 'SUCCESS':
                # Only flag as empty geometry if mesh count was explicitly reported as 0
                # JT/DGN converters don't report mesh counts, so we shouldn't assume empty
                if mesh_count_found and mesh_count == 0:
                    results['empty_geometry'] += 1
                    results['empty_files'].append({
                        'log': str(log_path),
                        'input': input_file
                    })
                else:
                    results['successful'] += 1
                    results['total_meshes'] += mesh_count
                    results['total_triangles'] += triangle_count
            elif status == 'FAILED':
                results['failed'] += 1
                error_key = f"Error {error_code}: {error_message or 'Unknown'}"
                results['error_summary'][error_key] += 1
                results['failed_files'].append({
                    'log': str(log_path),
                    'input': input_file,
                    'error': error_key
                })
            elif status == 'CRASH':
                results['crashes'] += 1
                results['crash_files'].append({
                    'log': str(log_path),
                    'input': input_file
                })
            else:  # UNKNOWN
                results['unknown'] += 1
                results['unknown_files'].append({
                    'log': str(log_path),
                    'input': input_file
                })
        
        except Exception as e:
            print(f"Warning: Failed to parse log {log_path}: {e}")
            continue
    
    return results

async def convert_files_in_dir(input_dir, output_dir, spec_path, num_concurrent=64, timeout=DEFAULT_TIMEOUT, skip_existing=False):
    """Asynchronously runs conversion over all input files using controlled concurrency."""
    start_time = time.time()
    
    # Get all CAD files in the directory
    cad_extensions = ['.jt', '.dgn', '.step', '.stp', '.iges', '.igs', '.sat', '.sab', '.par', '.psm', '.asm', '.prt', '.x_t', '.x_b', '.sldprt', '.sldasm', '.3dm', '.3ds', '.dae', '.fbx', '.obj', '.ply', '.stl']
    input_files = []
    
    # Collect all files matching CAD extensions (with or without version numbers)
    for ext in cad_extensions:
        # Match simple case: *.ext
        input_files.extend(list(Path(input_dir).rglob(f"*{ext}")))
        # Match versioned case: *.ext.* (where last part could be a version number)
        versioned_files = Path(input_dir).rglob(f"*{ext}.*")
        # Filter to only include files where the last part is a number
        input_files.extend([f for f in versioned_files if f.name.split('.')[-1].isdigit()])
    
    # Remove duplicates (in case a file is matched by multiple patterns)
    input_files = list(set(input_files))
    total_files = len(input_files)

    if total_files == 0:
        print("No CAD files to process")
        return

    if not os.path.exists(KIT_PATH):
        print(f"Kit path does not exist: {KIT_PATH}")
        return
    
    if not os.path.exists(JT_CONVERTER_PATH):
        print(f"JT script path does not exist: {JT_CONVERTER_PATH}")
        return
        
    if not os.path.exists(DGN_CONVERTER_PATH):
        print(f"DGN script path does not exist: {DGN_CONVERTER_PATH}")
        return
        
    if not os.path.exists(HOOPS_CONVERTER_PATH):
        print(f"Hoops script path does not exist: {HOOPS_CONVERTER_PATH}")
        return

    # Create timeout log file path in the parent directory of input_dir
    input_path = Path(input_dir)
    parent_dir = input_path.parent
    timeout_log_path = parent_dir / "conversion_timeout_log.txt"
    timeout_lock = asyncio.Lock()
    
    # Create output directory structure first
    os.makedirs(output_dir, exist_ok=True)
    
    # Create conversion log file path in the output directory
    output_path = Path(output_dir)
    
    # If skip_existing is true, create a timestamped log file to preserve previous logs
    if skip_existing:
        timestamp = time.strftime('%Y%m%d_%H%M%S')
        conversion_log_path = output_path / f"conversion_log_{timestamp}.txt"
    else:
        conversion_log_path = output_path / "conversion_log.txt"
    
    conversion_log_lock = asyncio.Lock()
    
    # Write conversion log header
    with open(conversion_log_path, 'w', encoding='utf-8') as f:
        f.write(f"CAD to USD Conversion Log\n")
        f.write(f"CAD Converter Version: {CAD_VERSION}\n")
        f.write(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Input Directory: {input_dir}\n")
        f.write(f"Output Directory: {output_dir}\n")
        f.write(f"Spec File: {spec_path}\n")
        f.write(f"Concurrent Processes: {num_concurrent}\n")
        f.write(f"Timeout: {format_time(timeout)}\n")
        f.write(f"Skip Existing: {skip_existing}\n")
        f.write(f"{'='*100}\n")
        f.write(f"STATUS\tINPUT_FILE\tOUTPUT_FILE\tTIME\tCONVERTER\tVERSION\n")
        f.write(f"{'='*100}\n")
    
    print(f"Starting conversion of {total_files} files with {num_concurrent} concurrent processes...")
    if skip_existing:
        print("Skip existing mode: ON (existing files will be skipped)")
    else:
        print("Skip existing mode: OFF (existing files will be overwritten)")
    print(f"Timeout log file: {timeout_log_path}")
    print(f"Conversion log file: {conversion_log_path}")

    # Process files with controlled concurrency
    with tqdm(total=total_files, desc="Converting files", unit="file") as pbar:
        # Process all files at once, but control concurrency with semaphore
        skipped_count = await process_files(input_files, input_dir, output_dir, spec_path, num_concurrent, timeout, skip_existing, pbar, timeout_log_path, timeout_lock, conversion_log_path, conversion_log_lock)

    total_time = time.time() - start_time
    processed_count = total_files - skipped_count
    
    # Write conversion log footer with summary
    with open(conversion_log_path, 'a', encoding='utf-8') as f:
        f.write(f"{'='*100}\n")
        f.write(f"Conversion Summary\n")
        f.write(f"{'='*100}\n")
        f.write(f"Total files found: {total_files}\n")
        f.write(f"Files skipped (already exist): {skipped_count}\n")
        f.write(f"Files processed: {processed_count}\n")
        f.write(f"Total time taken: {format_time(total_time)}\n")
        if processed_count > 0:
            f.write(f"Average time per file: {format_time(total_time/processed_count)}\n")
        f.write(f"Completed: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"\nConversion completed!")
    print(f"Total files found: {total_files}")
    if skip_existing and skipped_count > 0:
        print(f"Files skipped (already exist): {skipped_count}")
        print(f"Files processed: {processed_count}")
    else:
        print(f"Files processed: {processed_count}")
    print(f"Total time taken: {format_time(total_time)}")
    if processed_count > 0:
        print(f"Average time per file: {format_time(total_time/processed_count)}")
    print(f"Conversion log saved to: {conversion_log_path}")
    
    # Analyze Kit log files and generate report
    print(f"\n{'='*80}")
    print("Analyzing Kit log files...")
    print(f"{'='*80}")
    
    log_analysis = analyze_kit_logs(output_dir)
    
    if log_analysis:
        # Write detailed analysis to conversion log
        with open(conversion_log_path, 'a', encoding='utf-8') as f:
            f.write(f"\n{'='*100}\n")
            f.write(f"Kit Log Analysis\n")
            f.write(f"{'='*100}\n")
            f.write(f"Total Kit logs analyzed: {log_analysis['total_logs']}\n")
            f.write(f"Successful conversions:  {log_analysis['successful']}\n")
            f.write(f"Failed conversions:      {log_analysis['failed']}\n")
            f.write(f"Empty geometry warnings: {log_analysis['empty_geometry']}\n")
            if log_analysis['crashes'] > 0:
                f.write(f"Crashes:                 {log_analysis['crashes']}\n")
            if log_analysis['unknown'] > 0:
                f.write(f"Unknown status:          {log_analysis['unknown']}\n")
            f.write(f"\n")
            
            if log_analysis['successful'] > 0:
                f.write(f"Total meshes exported:   {log_analysis['total_meshes']:,}\n")
                f.write(f"Total triangles:         {log_analysis['total_triangles']:,}\n")
                f.write(f"\n")
            
            # Error summary
            if log_analysis['error_summary']:
                f.write(f"Error Summary:\n")
                for error_type, count in sorted(log_analysis['error_summary'].items(), key=lambda x: x[1], reverse=True):
                    f.write(f"  [{count:3d}] {error_type}\n")
                f.write(f"\n")
            
            # Failed files detail
            if log_analysis['failed_files']:
                f.write(f"Failed Files:\n")
                for failed in log_analysis['failed_files']:
                    if failed['input']:
                        f.write(f"  - {failed['input']}\n")
                        f.write(f"    {failed['error']}\n")
                f.write(f"\n")
            
            # Empty geometry files
            if log_analysis['empty_files']:
                f.write(f"Empty Geometry Files:\n")
                for empty in log_analysis['empty_files']:
                    if empty['input']:
                        f.write(f"  - {empty['input']}\n")
                f.write(f"\n")
            
            # Crash files
            if log_analysis['crash_files']:
                f.write(f"Crashed Files:\n")
                for crash in log_analysis['crash_files']:
                    if crash['input']:
                        f.write(f"  - {crash['input']}\n")
                    else:
                        # Fallback to showing log file path if input file couldn't be determined
                        f.write(f"  - (unknown input) log: {crash['log']}\n")
                f.write(f"\n")
            
            # Unknown status files
            if log_analysis['unknown_files']:
                f.write(f"Unknown Status Files:\n")
                for unknown in log_analysis['unknown_files']:
                    if unknown['input']:
                        f.write(f"  - {unknown['input']}\n")
                    else:
                        f.write(f"  - (unknown input) log: {unknown['log']}\n")
                f.write(f"\n")
        
        # Print summary to console
        print(f"\nKit Log Analysis Summary:")
        print(f"  Total logs analyzed:     {log_analysis['total_logs']}")
        print(f"  Successful conversions:  {log_analysis['successful']}")
        print(f"  Failed conversions:      {log_analysis['failed']}")
        if log_analysis['empty_geometry'] > 0:
            print(f"  Empty geometry warnings: {log_analysis['empty_geometry']}")
        if log_analysis['crashes'] > 0:
            print(f"  Crashes:                 {log_analysis['crashes']}")
        if log_analysis['unknown'] > 0:
            print(f"  Unknown status:          {log_analysis['unknown']}")
        
        if log_analysis['successful'] > 0:
            success_rate = (log_analysis['successful'] / log_analysis['total_logs']) * 100
            print(f"\n  Success rate:            {success_rate:.1f}%")
            print(f"  Total meshes exported:   {log_analysis['total_meshes']:,}")
            print(f"  Total triangles:         {log_analysis['total_triangles']:,}")
        
        # Show error summary
        if log_analysis['error_summary']:
            print(f"\n  Error Summary:")
            for error_type, count in sorted(log_analysis['error_summary'].items(), key=lambda x: x[1], reverse=True):
                print(f"    [{count:3d}] {error_type}")
        
        # Show failed files
        if log_analysis['failed_files']:
            print(f"\n  Failed files:")
            for failed in log_analysis['failed_files'][:10]:  # Show first 10
                if failed['input']:
                    print(f"    - {Path(failed['input']).name}")
            if len(log_analysis['failed_files']) > 10:
                print(f"    ... and {len(log_analysis['failed_files']) - 10} more (see conversion log)")
        
        print(f"\n{'='*80}")
        print(f"Detailed analysis saved to: {conversion_log_path}")
        print(f"{'='*80}")
    else:
        print("No Kit log files found to analyze.")

def write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, status, converter_type):
    """Write a conversion_log.txt for single-file conversion mode."""
    log_path = Path(output_dir) / "conversion_log.txt"
    time_str = format_time(elapsed_time)
    try:
        with open(log_path, 'w', encoding='utf-8') as f:
            f.write(f"CAD to USD Conversion Log\n")
            f.write(f"CAD Converter Version: {CAD_VERSION}\n")
            f.write(f"Started: {time.strftime('%Y-%m-%d %H:%M:%S')}\n")
            f.write(f"Mode: Single File\n")
            f.write(f"Input: {input_file}\n")
            f.write(f"Output: {output_file}\n")
            f.write(f"{'='*100}\n")
            f.write(f"{status}\t{input_file}\t{output_file}\t{time_str}\t{converter_type}\t{CAD_VERSION}\n")
            f.write(f"{'='*100}\n")
            f.write(f"Conversion Summary\n")
            f.write(f"{'='*100}\n")
            f.write(f"Total files: 1\n")
            f.write(f"Status: {status}\n")
            f.write(f"Total time: {time_str}\n")
        print(f"  Report:    {log_path}")
    except Exception as e:
        print(f"Warning: Could not write conversion log: {e}")


async def convert_single_file(input_file, output_file, spec_path, timeout=DEFAULT_TIMEOUT):
    """Convert a single CAD file to USD."""
    input_path = Path(input_file)
    output_path = Path(output_file)
    
    # Validate input file exists
    if not input_path.exists():
        print(f"Error: Input file does not exist: {input_file}")
        return False
    
    if not input_path.is_file():
        print(f"Error: Input path is not a file: {input_file}")
        return False
    
    # Validate spec file exists
    if not os.path.exists(spec_path):
        print(f"Error: Spec file does not exist: {spec_path}")
        return False
    
    # If output is a directory, construct the output file path using input base name
    if output_path.is_dir() or (not output_path.suffix):
        # Get the CAD extension from input file
        cad_ext = get_cad_extension(input_path)
        # Build output filename: base_name + cad_ext + .usdc
        input_stem = input_path.stem
        # Remove trailing version numbers if present (e.g., .1, .123)
        if input_stem.split('.')[-1].isdigit():
            input_stem = '.'.join(input_stem.split('.')[:-1])
        output_filename = f"{input_stem}{cad_ext}.usdc"
        output_path = output_path / output_filename
        output_file = str(output_path)
        print(f"Output is a directory, using filename: {output_filename}")
    
    # Create output directory if needed
    ensure_output_dir(output_file)
    
    # Get file extension
    file_ext = get_cad_extension(input_path)
    
    # Determine converter
    if file_ext == '.jt':
        converter_path = JT_CONVERTER_PATH
        converter_flag = 'omni.kit.converter.jt_core'
        converter_type = 'JT'
    elif file_ext == '.dgn':
        converter_path = DGN_CONVERTER_PATH
        converter_flag = 'omni.kit.converter.dgn_core'
        converter_type = 'DGN'
    else:
        converter_path = HOOPS_CONVERTER_PATH
        converter_flag = 'omni.kit.converter.hoops_core'
        converter_type = 'HOOPS'
    
    print(f"\nConverting single file:")
    print(f"  Input:     {input_file}")
    print(f"  Output:    {output_file}")
    print(f"  Converter: {converter_type}")
    print(f"  Spec:      {spec_path}")
    
    # Create log file path
    log_path = str(output_file) + ".kit.log"
    
    # Build Kit command using list for proper argument handling on Windows
    # Flags optimized for batch/headless processing based on NVIDIA best practices
    exec_script = f'"{converter_path}" --input-path "{input_file}" --output-path "{output_file}" --config-path "{spec_path}"'
    command = [
        KIT_PATH,
        '--allow-root',                                # CI/container compatibility
        '--no-window',                                 # Headless mode
        '--enable', converter_flag,
        # Batch processing optimizations
        '--/app/fastShutdown=1',                       # Clean batch shutdown
        '--/app/file/ignoreUnsavedOnExit=true',        # Don't prompt for unsaved files
        '--/app/content/emptyStageOnStart=false',      # Don't create empty stage
        '--/crashreporter/gatherUserStory=0',          # Faster crash handling
        # Logging configuration (quote path to handle spaces)
        f'--/log/file="{log_path}"',
        '--/log/fileLogLevel=1',
        '--/log/flushStandardStreamOutput=1',          # Flush output immediately
        # Execute converter script
        '--exec', exec_script
    ]
    
    # Run conversion
    start_time = time.time()
    log_file = open(log_path, 'w', encoding='utf-8')
    
    try:
        # Use subprocess_exec (not shell) for proper argument handling on Windows
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=log_file,
            stderr=log_file
        )
        
        # Wait with timeout
        await asyncio.wait_for(process.wait(), timeout=timeout)
        elapsed_time = time.time() - start_time
        
        log_file.close()
        
        # Properly close subprocess transports to avoid "unclosed transport" warnings on Windows
        if hasattr(process, '_transport') and process._transport:
            process._transport.close()
        
        # Check status
        actual_status, error_code, error_message = check_kit_log_status(log_path)
        output_dir = output_path.parent
        
        if actual_status == 'SUCCESS':
            print(f"\n[OK] Conversion completed successfully!")
            print(f"  Time taken: {format_time(elapsed_time)}")
            print(f"  Output:     {output_file}")
            print(f"  Log:        {log_path}")
            write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "SUCCESS", converter_type)
            return True
        elif actual_status == 'FAILED':
            print(f"\n[FAIL] Conversion failed (Error {error_code}: {error_message or 'Unknown'})")
            print(f"  Time taken: {format_time(elapsed_time)}")
            print(f"  Log:        {log_path}")
            write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "FAILED", converter_type)
            return False
        elif actual_status == 'CRASH':
            print(f"\n[FAIL] Conversion crashed")
            print(f"  Time taken: {format_time(elapsed_time)}")
            print(f"  Log:        {log_path}")
            write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "CRASH", converter_type)
            return False
        else:
            if process.returncode != 0:
                print(f"\n[FAIL] Conversion failed with return code: {process.returncode}")
                print(f"  Time taken: {format_time(elapsed_time)}")
                print(f"  Log:        {log_path}")
                write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "FAILED", converter_type)
                return False
            else:
                print(f"\n[OK] Conversion completed")
                print(f"  Time taken: {format_time(elapsed_time)}")
                print(f"  Output:     {output_file}")
                print(f"  Log:        {log_path}")
                write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "UNKNOWN", converter_type)
                return True
    
    except asyncio.TimeoutError:
        elapsed_time = time.time() - start_time
        try:
            process.kill()
            await process.wait()
        except:
            pass
        
        try:
            log_file.close()
        except:
            pass
        
        output_dir = output_path.parent
        print(f"\n[FAIL] Conversion timed out after {format_time(elapsed_time)}")
        print(f"  Log: {log_path}")
        write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "TIMEOUT", converter_type)
        return False
    
    except Exception as e:
        elapsed_time = time.time() - start_time
        try:
            log_file.close()
        except:
            pass
        
        output_dir = output_path.parent
        print(f"\n[FAIL] Error during conversion: {e}")
        print(f"  Time taken: {format_time(elapsed_time)}")
        print(f"  Log:        {log_path}")
        write_single_file_conversion_log(output_dir, input_file, output_file, elapsed_time, "ERROR", converter_type)
        return False

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Convert CAD files to USD format using the Omniverse Kit's converters. "
                    "Supports both single file and directory conversion."
    )
    parser.add_argument("input", help="Input CAD file or directory containing CAD files.")
    parser.add_argument("output", help="Output USD file (.usd/.usdc/.usda) or directory for converted files.")
    parser.add_argument("spec_path", help="Path to the converter specification JSON.")
    parser.add_argument("--num_concurrent", type=int, help="Number of concurrent conversion processes for directory mode (default: 64).", default=64)
    parser.add_argument("--timeout", type=int, help=f"Timeout per file in seconds (default: {DEFAULT_TIMEOUT}).", default=DEFAULT_TIMEOUT)
    parser.add_argument("--skip_existing", action="store_true", help="Skip files that already have converted output files (directory mode only).")
    
    # Optional Kit paths (override defaults)
    parser.add_argument("--kit_path", help=f"Path to Kit executable (default: <release_dir>/kit/kit.exe)")
    parser.add_argument("--release_dir", help=f"Path to Kit release directory (default: {DEFAULT_RELEASE_DIR})")
    parser.add_argument("--cad_version", help=f"CAD converter version (default: {DEFAULT_CAD_VERSION})")

    args = parser.parse_args()
    
    # Set global paths from arguments or defaults
    RELEASE_DIR = args.release_dir if args.release_dir else DEFAULT_RELEASE_DIR
    CAD_VERSION = args.cad_version if args.cad_version else DEFAULT_CAD_VERSION
    KIT_PATH = args.kit_path if args.kit_path else f"{RELEASE_DIR}/kit/kit.exe"
    JT_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/jt_main.py"
    DGN_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/dgn_main.py"
    HOOPS_CONVERTER_PATH = f"{RELEASE_DIR}/extscache/omni.services.convert.cad-{CAD_VERSION}/omni/services/convert/cad/services/process/hoops_main.py"
    
    # Validate Kit path exists
    if not os.path.exists(KIT_PATH):
        print(f"Error: Kit executable not found at: {KIT_PATH}")
        print(f"Please specify correct path using --kit_path or --release_dir")
        exit(1)
    
    # Determine if input is a file or directory
    input_path = Path(args.input)
    
    if not input_path.exists():
        print(f"Error: Input path does not exist: {args.input}")
        exit(1)
    
    if input_path.is_file():
        # Single file conversion mode
        print("=" * 80)
        print("SINGLE FILE CONVERSION MODE")
        print("=" * 80)
        success = asyncio.run(convert_single_file(args.input, args.output, args.spec_path, args.timeout))
        exit(0 if success else 1)
    
    elif input_path.is_dir():
        # Directory conversion mode
        print("=" * 80)
        print("DIRECTORY CONVERSION MODE")
        print("=" * 80)
        asyncio.run(convert_files_in_dir(args.input, args.output, args.spec_path, args.num_concurrent, args.timeout, args.skip_existing))
    
    else:
        print(f"Error: Input path is neither a file nor a directory: {args.input}")
        exit(1) 
