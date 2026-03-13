# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Concurrent USD Asset Validation Script

This script validates USD files using concurrent processing,
following the same pattern as cad_convert.py and optimize.py for consistency.

Features:
- Single file or directory validation
- Concurrent validation with configurable worker count
- Real-time progress tracking with visual progress bars
- Automatic report generation with comprehensive summaries
- Smart geometry validation (only when native geometry is present)
- Timeout handling for long-running validations
- CSV output support for detailed analysis

Usage:
    python validate.py <input_path> <output_path> [options]

Arguments:
    input_path      USD file or directory to validate
    output_path     Output directory for validation logs and reports

Options:
    --input_glob    Glob patterns to match input files (default: *.usdc *.usda *.usd)
    --recursive     Recursively search through subdirectories (directory mode only)
    --csv_output    Enable CSV output for validated files
    --num_concurrent Number of concurrent validation processes (default: 10)
    --timeout       Timeout per file in seconds (default: 7200)
    --skip_existing Skip files that already have validation results

Examples:
    # Single file
    python validate.py input.usd output/ --kit_path kit.exe
    
    # Single file with fix (output to directory, keeps filename)
    python validate.py input.usd output/ --fix --output-assets fixed/ --kit_path kit.exe
    
    # Single file with fix (output to specific file path, can convert format)
    python validate.py input.usdc output/ --fix --output-assets fixed/output.usda --kit_path kit.exe
    
    # Directory (non-recursive)
    python validate.py input/ output/ --kit_path kit.exe
    
    # Directory (recursive)
    python validate.py input/ output/ --recursive --csv_output --num_concurrent 5
"""

import asyncio
import argparse
import os
import re
import shutil
import signal
import sys
import time
import platform
import subprocess
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from collections import defaultdict

import json
import aiofiles
from tqdm import tqdm
from pxr import Usd
from dataclasses import dataclass, field


# ============================================================================
# PROCESS MANAGEMENT UTILITIES
# ============================================================================

def kill_process_tree(pid: int) -> None:
    """
    Forcefully kill a process and all its children.
    
    On Windows, process.kill() only kills the shell, not child processes like Kit.exe.
    On Unix/Linux, we need to kill the entire process group.
    This function handles both platforms correctly.
    
    Args:
        pid: Process ID to kill
    """
    if platform.system() == "Windows":
        try:
            # /F = force, /T = tree (kill children), /PID = process ID
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                capture_output=True,
                timeout=5
            )
        except Exception as e:
            print(f"\nWarning: Failed to kill process tree {pid}: {e}")
    else:
        # On Unix/Linux, kill the entire process group.
        # Security: pid originates from our own subprocess.Popen call, not external input.
        try:
            # First try graceful termination with SIGTERM
            os.killpg(os.getpgid(pid), signal.SIGTERM)  # NOSONAR - pid is from our subprocess
            time.sleep(0.5)  # Give it a moment to terminate gracefully
            # Force kill with SIGKILL if still alive
            try:
                os.killpg(os.getpgid(pid), signal.SIGKILL)  # NOSONAR - pid is from our subprocess
            except ProcessLookupError:
                # Process already terminated, which is fine
                pass
        except Exception as e:
            print(f"\nWarning: Failed to kill process group {pid}: {e}")
            # Fallback to simple kill
            try:
                os.kill(pid, signal.SIGKILL)  # NOSONAR - pid is from our subprocess
            except Exception:
                pass


# ============================================================================
# VALIDATION RULES CONFIGURATION
# ============================================================================

# Default validation categories (standard mode)
DEFAULT_VALIDATION_CATEGORIES = [
    "Basic",
    "Usd:Performance",
    "Usd:Schema",
    "Omni:Material",
    "Omni:Layout",
    "Omni:Basic",
    # "Omni:Geometry" is conditionally added based on native geometry
]

# Mapping of categories to their individual rules
# Used in fine-grained mode to run each rule as a separate process
CATEGORY_RULES = {
    'Basic': [
        'ByteAlignmentChecker',
        'CompressionChecker',
        'MissingReferenceChecker',
        'StageMetadataChecker',
        'TextureChecker',
        'PrimEncapsulationChecker',
        'NormalMapTextureChecker',
    ],
    'Omni:Basic': [
        'KindChecker',
        'ExtentsChecker',
        'TypeChecker',
        'LayerSpecChecker',
        'UnicodeNameChecker',
    ],
    'Omni:Layout': [
        'OmniDefaultPrimChecker',
        'OmniOrphanedPrimChecker',
    ],
    'Omni:Material': [
        'MaterialPathChecker',
        'MaterialOutOfScopeChecker',
        'MaterialOldMdlSchemaChecker',
        'ShaderImplementationSourceChecker',
        'OmniMaterialUsdPreviewSurfaceChecker',
    ],
    'Omni:Geometry': [
        'CoincidingGeometryChecker',
        'DegenerateGeometryChecker',
        'DuplicateFaceChecker',
        'DuplicateGeometryChecker',
        'EmptyLeafChecker',
        'FlatHierarchiesChecker',
        'FuzzyDuplicateGeometryChecker',
        'HiddenMeshesChecker',
        'HighVertexCountChecker',
        'NonManifoldChecker',
        'NormalsChecker',
        'PrimitiveFitChecker',
        'SparseMeshChecker',
        'ZeroAreaFacesChecker',
    ],
    'Usd:Performance': [
        'AlmostExtremeExtentChecker',
        'PointsPrecisionErrorChecker',
        'PointsPrecisionWarningChecker',
        'UsdAsciiPerformanceChecker',
        'RedundantTimeSamplesChecker',
    ],
    'Usd:Schema': [
        'UsdDanglingMaterialBinding',
        'UsdGeomSubsetChecker',
        'UsdLuxSchemaChecker',
        'UsdMaterialBindingApi',
        'SkelBindingAPIAppliedChecker',
    ],
}


@dataclass
class RuleValidationResult:
    """Result of validating a single rule."""
    rule: str
    category: str
    file_path: Path
    success: bool = False
    duration: float = 0.0
    start_time: datetime = None
    end_time: datetime = None
    log_file: Path = None
    return_code: int = None
    error_message: str = None
    issues: Dict = field(default_factory=dict)
    
    def to_dict(self) -> Dict:
        return {
            'rule': self.rule,
            'category': self.category,
            'file_path': str(self.file_path),
            'success': self.success,
            'duration': self.duration,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'log_file': str(self.log_file) if self.log_file else None,
            'return_code': self.return_code,
            'error_message': self.error_message,
            'issues': self.issues,
        }


def get_rules_for_categories(categories: List[str], include_geometry: bool = False) -> List[Tuple[str, str]]:
    """
    Get list of (rule, category) tuples for the given categories.
    
    Args:
        categories: List of category names
        include_geometry: Whether to include Omni:Geometry rules
        
    Returns:
        List of (rule_name, category_name) tuples
    """
    rules = []
    for category in categories:
        if category == 'Omni:Geometry' and not include_geometry:
            continue
        if category in CATEGORY_RULES:
            for rule in CATEGORY_RULES[category]:
                rules.append((rule, category))
    return rules


def get_windows_version() -> str:
    """
    Get the actual Windows version (handles Windows 11 detection).
    
    Returns:
        str: Windows version string (e.g., "Windows 11", "Windows 10")
    """
    if platform.system() != 'Windows':
        return f"{platform.system()} {platform.release()}"
    
    # Get build number from platform.version()
    # Format is typically: "10.0.22631" where 22631 is the build number
    version_info = platform.version()
    try:
        build_number = int(version_info.split('.')[-1])
        if build_number >= 22000:
            return f"Windows 11 (Build {build_number})"
        else:
            return f"Windows 10 (Build {build_number})"
    except (ValueError, IndexError):
        # Fallback to generic version if parsing fails
        return f"Windows {platform.release()}"


# ============================================================================
# VALIDATION REPORT PARSING FUNCTIONS
# ============================================================================

def parse_summary_section(log_content: str) -> Tuple[Dict, Dict]:
    """
    Parse the summary section from a validation log file.
    
    Args:
        log_content: Content of the validation log file
        
    Returns:
        Tuple of (rule_results, severity_totals)
    """
    # Regular expressions to match the summary sections
    rule_pattern = r"(\w+): (\d+) Failures / (\d+) Warnings / (\d+) Errors / (\d+) Infos"
    severity_pattern = r"(Failures|Warnings|Errors|Infos): (\d+)"
    
    # Store results per file
    rule_results = defaultdict(lambda: {'Failures': 0, 'Warnings': 0, 'Errors': 0, 'Infos': 0})
    severity_totals = defaultdict(int)
    
    # Find all rule matches
    rule_matches = re.finditer(rule_pattern, log_content)
    for match in rule_matches:
        rule_name = match.group(1)
        failures, warnings, errors, infos = map(int, match.groups()[1:])
        rule_results[rule_name]['Failures'] += failures
        rule_results[rule_name]['Warnings'] += warnings 
        rule_results[rule_name]['Errors'] += errors
        rule_results[rule_name]['Infos'] += infos
        
    # Find all severity matches
    severity_matches = re.finditer(severity_pattern, log_content)
    for match in severity_matches:
        severity_type = match.group(1)
        count = int(match.group(2))
        severity_totals[severity_type] += count
        
    return rule_results, severity_totals


def parse_timing_section(log_content: str) -> Tuple[Dict[str, float], float]:
    """
    Parse the "Time per Rule" section from a validation log file.
    
    Args:
        log_content: Content of the validation log file
        
    Returns:
        Tuple of (rule_timings dict, total_time)
        rule_timings maps rule name to time in seconds
    """
    rule_timings = {}
    total_time = 0.0
    
    # Pattern for individual rule timing: "RuleName: 0.123 s."
    rule_timing_pattern = r"\[omni_asset_validator\]\s+(\w+):\s+([\d.]+)\s+s\."
    
    # Pattern for total time: "Total Time: 0.69 s."
    total_pattern = r"\[omni_asset_validator\]\s+Total Time:\s+([\d.]+)\s+s\."
    
    # Find all rule timing matches
    rule_matches = re.finditer(rule_timing_pattern, log_content)
    for match in rule_matches:
        rule_name = match.group(1)
        time_sec = float(match.group(2))
        # Skip if this is actually the Total Time line
        if rule_name != "Total":
            rule_timings[rule_name] = time_sec
    
    # Find total time
    total_match = re.search(total_pattern, log_content)
    if total_match:
        total_time = float(total_match.group(1))
    
    return rule_timings, total_time


def process_log_file_for_fixes(file_path: str) -> List[str]:
    """
    Process a single log file to extract successful fixes.
    
    Args:
        file_path: Path to the log file
        
    Returns:
        List of fix entries
    """
    # Look for lines with dots followed by FixStatus.SUCCESS
    fix_pattern = re.compile(r'\.{1,500}FixStatus\.SUCCESS')
    fix_entries = []

    try:
        with open(file_path, 'r') as file:
            content = file.readlines()

        for line in content:
            # Check if the line contains the dots pattern followed by FixStatus.SUCCESS
            if re.search(fix_pattern, line):
                cleaned_line = line.strip()
                if cleaned_line:
                    fix_entries.append(cleaned_line)
    except Exception as e:
        print(f"Warning: Could not process fixes from {file_path}: {e}")

    return fix_entries


def process_log_file_for_errors(file_path: str) -> List[str]:
    """
    Process a single log file to extract errors.
    
    Args:
        file_path: Path to the log file
        
    Returns:
        List of error messages
    """
    error_pattern = re.compile(r'^.*?\[Error\] \[omni_asset_validator\] ')
    error_files = []

    try:
        with open(file_path, 'r') as file:
            content = file.readlines()

        for line in content:
            match = error_pattern.match(line)
            if match:
                cleaned_line = re.sub(error_pattern, '', line).strip()
                if cleaned_line:
                    error_files.append(cleaned_line)
    except Exception as e:
        print(f"Warning: Could not process errors from {file_path}: {e}")

    return error_files


def process_log_file_for_warnings(file_path: str) -> List[str]:
    """
    Process a single log file to extract warnings.
    
    Args:
        file_path: Path to the log file
        
    Returns:
        List of warning messages
    """
    warning_pattern = re.compile(r'^.*?\[Warning\] \[omni_asset_validator\] ')
    warning_files = []

    try:
        with open(file_path, 'r') as file:
            content = file.readlines()

        for line in content:
            match = warning_pattern.match(line)
            if match:
                cleaned_line = re.sub(warning_pattern, '', line).strip()
                if cleaned_line:
                    warning_files.append(cleaned_line)
    except Exception as e:
        print(f"Warning: Could not process warnings from {file_path}: {e}")

    return warning_files


def extract_validation_execution_details(file_path: str) -> Dict[str, str]:
    """
    Extract validation execution details from log file.
    
    Args:
        file_path: Path to the log file
        
    Returns:
        Dict with native_geometry and omni_geometry_check keys
    """
    details = {
        'native_geometry': 'Unknown',
        'omni_geometry_check': 'Unknown'
    }
    
    try:
        with open(file_path, 'r') as file:
            content = file.read()
        
        # Look for the execution details section
        if 'VALIDATION EXECUTION DETAILS' in content:
            # Extract native geometry detected
            native_geo_match = re.search(r'Native geometry detected:\s+(Yes|No)', content)
            if native_geo_match:
                details['native_geometry'] = native_geo_match.group(1)
            
            # Extract Omni:Geometry check status
            omni_geo_match = re.search(r'Omni:Geometry check:\s+(ENABLED|SKIPPED)', content)
            if omni_geo_match:
                details['omni_geometry_check'] = omni_geo_match.group(1)
    
    except Exception as e:
        print(f"Warning: Could not extract execution details from {file_path}: {e}")
    
    return details


# ============================================================================
# CONFIGURATION AND GLOBALS
# ============================================================================

# Default paths (can be overridden via command-line arguments)
DEFAULT_KIT_PATH = "D:/build/109.0/kit-app-template/_build/windows-x86_64/release/kit/kit.exe"

# Configuration - will be set from command line or config
KIT_PATH = None
VALIDATION_PATH = None
VALIDATOR_VERSION = None
SO_VALIDATOR_VERSION = None
DEFAULT_TIMEOUT = 7200  # 2 hours

# Global variables for progress tracking
progress_bar: Optional[tqdm] = None
progress_lock = asyncio.Lock()

# Statistics tracking
validation_stats = {
    'total_files': 0,
    'processed_files': 0,
    'skipped_files': 0,
    'failed_files': 0,
    'timed_out_files': 0,
    'start_time': None,
    'end_time': None
}

# Enable ANSI support on Windows
if os.name == 'nt':
    import ctypes
    kernel32 = ctypes.windll.kernel32
    kernel32.SetConsoleMode(kernel32.GetStdHandle(-11), 7)


def check_for_native_geometry(file_name: Path) -> bool:
    """
    Check if the stage contains native geometry that is not referenced, payloaded, or sublayered in.
    
    Args:
        file_name: Path to the USD stage
        
    Returns:
        bool: True if the stage contains native geometry
    """
    try:
        stage = Usd.Stage.Open(str(file_name))
        if not stage:
            return False
            
        root_layer = stage.GetRootLayer()
        
        # Check each prim in the stage
        for prim in stage.Traverse():
            if prim.IsA("Mesh"):
                # Check if it's not referenced or payloaded
                if not prim.HasAuthoredPayloads() and not prim.HasAuthoredReferences():
                    # Check if it's defined in the root layer
                    prim_stack = prim.GetPrimStack()
                    if prim_stack and prim_stack[0].layer == root_layer:
                        return True
        return False
    except Exception as e:
        print(f"\nWarning: Could not check geometry for {file_name}: {e}")
        return False


# ============================================================================
# FINE-GRAINED VALIDATION (PER-RULE)
# ============================================================================

async def validate_single_rule(
    file_name: Path,
    rule: str,
    category: str,
    output_dir: Path,
    timeout: int = DEFAULT_TIMEOUT,
    fix: bool = False,
    enable_csv_output: bool = False,
) -> RuleValidationResult:
    """
    Validate a single USD file with a single validation rule.
    
    This runs one Kit process per rule, providing:
    - Accurate per-rule timing
    - Process isolation (one rule hanging doesn't block others)
    - Better diagnostics for identifying slow/problematic rules
    
    Args:
        file_name: Path to the USD file to validate
        rule: Name of the validation rule to run (e.g., 'ExtentsChecker')
        category: Category the rule belongs to (for logging)
        output_dir: Directory to save validation log
        timeout: Timeout in seconds for this rule
        fix: Apply fixes for validation errors
        enable_csv_output: Whether to generate CSV output for this rule
        
    Returns:
        RuleValidationResult with timing and issue information
    """
    result = RuleValidationResult(
        rule=rule,
        category=category,
        file_path=file_name,
        start_time=datetime.now()
    )
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Create log and CSV files for this rule
    safe_rule = rule.replace(':', '_')
    log_file = output_dir / f"{safe_rule}.log"
    csv_file = output_dir / f"{safe_rule}.csv" if enable_csv_output else None
    result.log_file = log_file
    
    # Build validation command for single rule using -r flag
    command = (
        f'"{KIT_PATH}" '
        '--allow-root '
        '--no-window '
        f'--enable "{VALIDATOR_VERSION}" '
    )
    
    if SO_VALIDATOR_VERSION:
        command += f'--enable "omni.scene.optimizer.validators-{SO_VALIDATOR_VERSION}" '
    
    command += (
        '--enable "omni.usd_resolver" '
        '--enable omni.kit.pip_archive '
        '--/app/fastShutdown=1 '
        '--/app/file/ignoreUnsavedOnExit=true '
        '--/app/content/emptyStageOnStart=false '
        '--/crashreporter/gatherUserStory=0 '
        f'--/log/file="{log_file}" '
        '--/log/fileLogLevel=verbose '
        '--/log/flushStandardStreamOutput=1 '
        f'--exec "\\"{VALIDATION_PATH}\\" '
        '--no-variants '
    )

    if fix:
        command += '-f '

    # Use -r flag to run single rule
    command += f'-r {rule} '
    
    # Add CSV output if enabled
    if csv_file:
        command += f'--csv-output \"{csv_file}\" '
    
    command += f'"{str(file_name)}"'
    command += '"'
    
    # Track timing
    start_perf = time.perf_counter()
    
    # Start the validation process
    # On Unix/Linux, start_new_session=True creates a new process group
    # This allows us to kill the entire group on timeout
    kwargs = {
        'stdout': asyncio.subprocess.PIPE,
        'stderr': asyncio.subprocess.PIPE
    }
    if platform.system() != "Windows":
        kwargs['start_new_session'] = True
    
    process = await asyncio.create_subprocess_shell(command, **kwargs)
    
    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=timeout
        )
        result.return_code = process.returncode
        result.success = (process.returncode == 0)
        
    except asyncio.TimeoutError:
        # Kill the entire process tree (important on Windows where Kit spawns child processes)
        if process.pid:
            kill_process_tree(process.pid)
        process.kill()
        await process.wait()
        result.success = False
        result.error_message = f"Timeout after {timeout}s"
        result.return_code = -1
        
    finally:
        if hasattr(process, '_transport') and process._transport:
            process._transport.close()
    
    # Record timing
    result.end_time = datetime.now()
    result.duration = time.perf_counter() - start_perf
    
    # Parse issues from log file
    if log_file.exists():
        try:
            with open(log_file, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            rule_results, severity_totals = parse_summary_section(content)
            result.issues = {
                'rules': dict(rule_results),
                'severity': dict(severity_totals)
            }
            # Check for actual failures/errors
            if severity_totals.get('Errors', 0) > 0:
                result.success = False
        except Exception as e:
            result.error_message = f"Failed to parse log: {e}"
    
    # Append timing info to log file
    try:
        async with aiofiles.open(log_file, 'a') as f:
            await f.write("\n" + "=" * 80 + "\n")
            await f.write("RULE VALIDATION TIMING\n")
            await f.write("=" * 80 + "\n")
            await f.write(f"Rule:             {rule}\n")
            await f.write(f"Category:         {category}\n")
            await f.write(f"File:             {file_name}\n")
            await f.write(f"Start time:       {result.start_time.strftime('%Y-%m-%d %H:%M:%S.%f')}\n")
            await f.write(f"End time:         {result.end_time.strftime('%Y-%m-%d %H:%M:%S.%f')}\n")
            await f.write(f"Duration:         {result.duration:.3f}s\n")
            await f.write(f"Exit code:        {result.return_code}\n")
            await f.write(f"Success:          {result.success}\n")
    except Exception:
        pass
    
    return result


async def validate_file_fine_grained(
    file_name: Path,
    output_dir: Path,
    num_concurrent: int = 8,
    timeout_per_rule: int = 600,
    fix: bool = False,
    include_geometry: bool = False,
    enable_csv_output: bool = False,
) -> Tuple[bool, Dict[str, RuleValidationResult], Dict]:
    """
    Validate a single file by running each rule as a separate Kit process.
    
    This provides accurate per-rule timing and better isolation.
    
    Args:
        file_name: Path to the USD file to validate
        output_dir: Base output directory for logs
        num_concurrent: Max concurrent rule validations (global limit)
        timeout_per_rule: Timeout per rule in seconds
        fix: Apply fixes for validation errors
        include_geometry: Include Omni:Geometry rules
        enable_csv_output: Whether to generate CSV output for each rule
        
    Returns:
        Tuple of (all_success, results_by_rule, timing_summary)
    """
    # Create rules subdirectory for this file
    rules_dir = output_dir / f"{file_name.stem}_rules"
    rules_dir.mkdir(parents=True, exist_ok=True)
    
    # Get all rules to run
    categories = DEFAULT_VALIDATION_CATEGORIES.copy()
    if include_geometry:
        categories.append('Omni:Geometry')
    
    rules = get_rules_for_categories(categories, include_geometry)
    
    print(f"\nFine-grained validation: {len(rules)} rules for {file_name.name}")
    
    # Track overall timing
    overall_start = datetime.now()
    overall_start_perf = time.perf_counter()
    
    # Use semaphore for global concurrency control
    semaphore = asyncio.Semaphore(num_concurrent)
    
    async def run_rule_with_semaphore(rule: str, category: str) -> RuleValidationResult:
        async with semaphore:
            return await validate_single_rule(
                file_name, rule, category, rules_dir,
                timeout=timeout_per_rule, fix=fix, enable_csv_output=enable_csv_output
            )
    
    # Run all rules concurrently (bounded by semaphore)
    tasks = [run_rule_with_semaphore(rule, cat) for rule, cat in rules]
    results = await asyncio.gather(*tasks, return_exceptions=True)
    
    # Process results
    results_by_rule = {}
    all_success = True
    
    for i, result in enumerate(results):
        rule, category = rules[i]
        if isinstance(result, Exception):
            # Task raised an exception
            results_by_rule[rule] = RuleValidationResult(
                rule=rule,
                category=category,
                file_path=file_name,
                success=False,
                error_message=str(result)
            )
            all_success = False
        else:
            results_by_rule[rule] = result
            if not result.success:
                all_success = False
    
    # Calculate timing summary
    overall_duration = time.perf_counter() - overall_start_perf
    sum_durations = sum(r.duration for r in results_by_rule.values())
    
    timing_summary = {
        'overall_start': overall_start.isoformat(),
        'overall_end': datetime.now().isoformat(),
        'overall_duration': overall_duration,
        'sum_rule_durations': sum_durations,
        'parallelization_efficiency': sum_durations / overall_duration if overall_duration > 0 else 0,
        'num_rules': len(rules),
        'num_concurrent': num_concurrent,
    }
    
    # Write timing summary JSON
    timing_file = output_dir / f"{file_name.stem}_timing.json"
    timing_data = {
        'file': str(file_name),
        'timing': timing_summary,
        'rules': {rule: r.to_dict() for rule, r in results_by_rule.items()}
    }
    try:
        with open(timing_file, 'w', encoding='utf-8') as f:
            json.dump(timing_data, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not write timing file: {e}")
    
    # Create aggregated summary log
    await create_aggregated_summary(file_name, output_dir, results_by_rule, timing_summary, include_geometry)
    
    # Generate CSV output in fine-grained mode
    await create_fine_grained_csv(file_name, output_dir, results_by_rule)
    
    return all_success, results_by_rule, timing_summary


async def create_aggregated_summary(
    file_name: Path,
    output_dir: Path,
    results_by_rule: Dict[str, RuleValidationResult],
    timing_summary: Dict,
    include_geometry: bool
) -> None:
    """
    Create an aggregated summary log combining all rule results.
    """
    summary_file = output_dir / f"{file_name.stem}.log"
    
    # Aggregate results by category
    by_category = defaultdict(list)
    for rule, result in results_by_rule.items():
        by_category[result.category].append(result)
    
    # Aggregate issue counts
    total_failures = 0
    total_warnings = 0
    total_errors = 0
    total_infos = 0
    
    async with aiofiles.open(summary_file, 'w', encoding='utf-8') as f:
        await f.write("=" * 80 + "\n")
        await f.write("FINE-GRAINED VALIDATION SUMMARY\n")
        await f.write("=" * 80 + "\n")
        await f.write(f"File:                     {file_name}\n")
        await f.write(f"Validation mode:          Fine-grained (per-rule)\n")
        await f.write(f"Total rules:              {len(results_by_rule)}\n")
        await f.write(f"Concurrent processes:     {timing_summary['num_concurrent']}\n")
        await f.write(f"Overall duration:         {timing_summary['overall_duration']:.3f}s\n")
        await f.write(f"Sum of rule durations:    {timing_summary['sum_rule_durations']:.3f}s\n")
        await f.write(f"Parallelization speedup:  {timing_summary['parallelization_efficiency']:.2f}x\n")
        await f.write(f"Native geometry:          {'Yes' if include_geometry else 'No'}\n")
        await f.write(f"Omni:Geometry check:      {'ENABLED' if include_geometry else 'SKIPPED'}\n")
        await f.write("\n")
        
        # Per-rule timing
        await f.write("=" * 80 + "\n")
        await f.write("RULE TIMING (sorted by duration)\n")
        await f.write("=" * 80 + "\n")
        
        sorted_results = sorted(results_by_rule.values(), key=lambda r: r.duration, reverse=True)
        for result in sorted_results:
            status = "[OK]" if result.success else "[FAIL]"
            await f.write(f"{status} {result.rule:<40} {result.duration:>10.3f}s  ({result.category})\n")
        
        await f.write("\n")
        
        # Per-category summary
        await f.write("=" * 80 + "\n")
        await f.write("RESULTS BY CATEGORY\n")
        await f.write("=" * 80 + "\n")
        
        for category in sorted(by_category.keys()):
            cat_results = by_category[category]
            cat_duration = sum(r.duration for r in cat_results)
            cat_success = all(r.success for r in cat_results)
            status = "[OK]" if cat_success else "[FAIL]"
            
            await f.write(f"\n{status} {category} ({len(cat_results)} rules, {cat_duration:.3f}s total)\n")
            await f.write("-" * 60 + "\n")
            
            for result in sorted(cat_results, key=lambda r: r.rule):
                rule_status = "[OK]" if result.success else "[FAIL]"
                await f.write(f"  {rule_status} {result.rule:<35} {result.duration:>8.3f}s\n")
                
                # Aggregate issues
                if result.issues and 'severity' in result.issues:
                    sev = result.issues['severity']
                    total_failures += sev.get('Failures', 0)
                    total_warnings += sev.get('Warnings', 0)
                    total_errors += sev.get('Errors', 0)
                    total_infos += sev.get('Infos', 0)
        
        await f.write("\n")
        
        # Overall summary
        await f.write("=" * 80 + "\n")
        await f.write("SUMMARY BY SEVERITY (aggregated from all rules)\n")
        await f.write("=" * 80 + "\n")
        await f.write(f"Failures: {total_failures}\n")
        await f.write(f"Warnings: {total_warnings}\n")
        await f.write(f"Errors:   {total_errors}\n")
        await f.write(f"Infos:    {total_infos}\n")
        
        await f.write("\n")
        await f.write("=" * 80 + "\n")
        await f.write("VALIDATION EXECUTION DETAILS\n")
        await f.write("=" * 80 + "\n")
        await f.write(f"File validated:           {file_name}\n")
        await f.write(f"Timestamp:                {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        await f.write(f"Native geometry detected: {'Yes' if include_geometry else 'No'}\n")
        await f.write(f"Omni:Geometry check:      {'ENABLED' if include_geometry else 'SKIPPED'}\n")
        await f.write(f"Fix mode:                 DISABLED\n")  # TODO: track fix mode
        await f.write(f"Validation mode:          Fine-grained\n")


async def create_fine_grained_csv(
    file_name: Path,
    output_dir: Path,
    results_by_rule: Dict[str, RuleValidationResult]
) -> None:
    """
    Merge individual rule CSV files into a single aggregated CSV.
    
    Each rule generates its own CSV via Kit's --csv-output flag.
    This function merges them into one file matching the standard validation format.
    
    Args:
        file_name: Path to the USD file that was validated
        output_dir: Directory where the CSV should be written (parent of _rules dir)
        results_by_rule: Dictionary of rule results
    """
    csv_file = output_dir / f"{file_name.stem}.csv"
    rules_dir = output_dir / f"{file_name.stem}_rules"
    
    try:
        # Collect all CSV rows from individual rule CSVs
        all_rows = []
        header_written = False
        
        for rule_name, result in results_by_rule.items():
            rule_csv = rules_dir / f"{rule_name}.csv"
            
            if rule_csv.exists():
                try:
                    with open(rule_csv, 'r', encoding='utf-8') as f:
                        lines = f.readlines()
                        
                        # Skip header from individual CSVs (except first time)
                        start_idx = 0 if not header_written else 1
                        
                        if lines:
                            if not header_written and lines:
                                # Include header from first CSV
                                all_rows.extend(lines)
                                header_written = True
                            elif len(lines) > 1:
                                # Skip header, add data rows
                                all_rows.extend(lines[1:])
                                
                except Exception as e:
                    print(f"Warning: Could not read CSV for {rule_name}: {e}")
        
        # Write merged CSV
        if all_rows:
            async with aiofiles.open(csv_file, 'w', encoding='utf-8') as f:
                await f.write(''.join(all_rows))
        else:
            # Create empty CSV with just header if no issues found
            async with aiofiles.open(csv_file, 'w', encoding='utf-8') as f:
                await f.write("Rule,Severity,Message\n")
                
    except Exception as e:
        print(f"Warning: Could not create merged CSV file: {e}")


async def validate_file(
    file_name: Path,
    output_dir: Path,
    enable_csv_output: bool = False,
    timeout: int = DEFAULT_TIMEOUT,
    fix: bool = False,
    output_assets_dir: Path = None,
    native_geometry_filter: bool = True,
    feature: str = None,
    feature_version: str = "1.0.0",
    predicate: str = "Any"
) -> Tuple[bool, Optional[str]]:
    """
    Validate a single USD file asynchronously.
    
    Args:
        file_name: Path to the USD file to validate
        output_dir: Directory to save validation results (logs)
        enable_csv_output: Whether to generate CSV output
        timeout: Timeout in seconds
        fix: Apply fixes for validation errors
        output_assets_dir: Path for fixed assets (only used if fix=True)
                          Can be a directory (preserves filename) or specific file path
                          If file extension differs, automatically converts USD format
        native_geometry_filter: If True, only run Omni:Geometry if native geometry detected.
                               If False, always run Omni:Geometry checks.
                               Ignored if feature is specified.
        feature: Feature name to validate against (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature (default: "1.0.0")
        predicate: Severity filter for feature validation (default: "Any")
        
    Returns:
        Tuple of (success, error_message)
    """
    global progress_bar
    
    # Ensure output directory exists
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # If fix is enabled and output_assets_dir is provided, copy file first
    target_file = file_name
    if fix and output_assets_dir:
        # Detect if output_assets_dir is a file path or directory
        # Check if it has a USD extension (file) or should be treated as directory
        if output_assets_dir.suffix in ['.usd', '.usda', '.usdc']:
            # Treat as specific output file path
            target_file = output_assets_dir
            target_file.parent.mkdir(parents=True, exist_ok=True)
        else:
            # Treat as directory, preserve original filename
            output_assets_dir.mkdir(parents=True, exist_ok=True)
            target_file = output_assets_dir / file_name.name
        
        # Copy/convert the file to target format
        try:
            # If the file extension is different, use USD to properly convert format
            if file_name.suffix != target_file.suffix:
                # Open the USD stage and export to the target format
                stage = Usd.Stage.Open(str(file_name))
                if not stage:
                    return False, f"Failed to open USD file: {file_name}"
                stage.Export(str(target_file))
            else:
                # Same format, just copy
                shutil.copy2(file_name, target_file)
        except Exception as e:
            return False, f"Failed to copy/convert file: {e}"
    
    log_file = output_dir / f"{target_file.stem}.log"
    csv_path = output_dir / f"{target_file.stem}.csv" if enable_csv_output else None

    # Build validation command
    # Flags optimized for batch/headless processing based on NVIDIA best practices
    command = (
        f'"{KIT_PATH}" '
        '--allow-root '                                # CI/container compatibility
        '--no-window '                                 # Headless mode
        f'--enable "{VALIDATOR_VERSION}" '
    )
    
    # Add Scene Optimizer Validators if version is provided
    if SO_VALIDATOR_VERSION:
        command += f'--enable "omni.scene.optimizer.validators-{SO_VALIDATOR_VERSION}" '
    
    command += (
        '--enable "omni.usd_resolver" '
        '--enable omni.kit.pip_archive '
        # Batch processing optimizations
        '--/app/fastShutdown=1 '                       # Clean batch shutdown
        '--/app/file/ignoreUnsavedOnExit=true '        # Don't prompt for unsaved files
        '--/app/content/emptyStageOnStart=false '      # Don't create empty stage
        '--/crashreporter/gatherUserStory=0 '          # Faster crash handling
        # Logging configuration
        f'--/log/file="{log_file}" '
        '--/log/fileLogLevel=verbose '
        '--/log/flushStandardStreamOutput=1 '          # Flush output immediately
        # Execute validation script (quote path to handle spaces)
        f'--exec "\\"{VALIDATION_PATH}\\" '
        '--no-variants '
    )
    
    # Add fix flag if enabled
    if fix:
        command += '-f '
    
    # Use feature-based validation OR category-based validation
    if feature:
        # Feature mode - validate against a specific feature
        feature_spec = f"{feature}@{feature_version}" if feature_version else feature
        command += f'--feature {feature_spec} '
        if predicate and predicate != "Any":
            command += f'--predicate {predicate} '
        # Feature mode doesn't use native geometry detection
        has_native_geometry = False
        include_geometry = False
    else:
        # Standard category mode
        command += (
            '-c Basic '
            '-c Usd:Performance '
            '-c Usd:Schema '
            '-c Omni:Material '
            '-c Omni:Layout '
            '-c Omni:Basic '
        )

        # Add Geometry check based on native geometry filter (only in category mode)
        has_native_geometry = check_for_native_geometry(file_name)
        include_geometry = has_native_geometry if native_geometry_filter else True
        if include_geometry:
            command += '-c Omni:Geometry '

    if csv_path:
        command += f'--csv-output \"{csv_path}\" '

    # Quote the file path to handle spaces in filenames
    command += f'\"{str(target_file)}\""'

    # Start the validation process
    # On Unix/Linux, start_new_session=True creates a new process group
    # This allows us to kill the entire group on timeout
    kwargs = {
        'stdout': asyncio.subprocess.PIPE,
        'stderr': asyncio.subprocess.PIPE
    }
    if platform.system() != "Windows":
        kwargs['start_new_session'] = True
    
    process = await asyncio.create_subprocess_shell(command, **kwargs)
    
    # Wait for the process to complete
    try:
        stdout, stderr = await asyncio.wait_for(
            process.communicate(),
            timeout=timeout
        )
    except asyncio.TimeoutError:
        # Kill the entire process tree (important on Windows where Kit spawns child processes)
        if process.pid:
            kill_process_tree(process.pid)
        process.kill()
        await process.wait()  # Ensure process is fully terminated
        return False, "Timeout"
    finally:
        # Properly close subprocess transports to avoid "unclosed transport" warnings on Windows
        if hasattr(process, '_transport') and process._transport:
            process._transport.close()

    # Append command information to log file
    try:
        async with aiofiles.open(log_file, 'a') as f:
            await f.write("\n" + "=" * 80 + "\n")
            await f.write("VALIDATION EXECUTION DETAILS\n")
            await f.write("=" * 80 + "\n")
            await f.write(f"File validated:           {target_file}\n")
            await f.write(f"Timestamp:                {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
            if feature:
                await f.write(f"Validation mode:          Feature ({feature}@{feature_version})\n")
                if predicate and predicate != "Any":
                    await f.write(f"Severity filter:          {predicate}\n")
            else:
                await f.write(f"Native geometry detected: {'Yes' if has_native_geometry else 'No'}\n")
                await f.write(f"Omni:Geometry check:      {'ENABLED' if include_geometry else 'SKIPPED'}\n")
            await f.write(f"Fix mode:                 {'ENABLED' if fix else 'DISABLED'}\n")
            await f.write(f"Exit code:                {process.returncode}\n")
            await f.write("\nCOMMAND EXECUTED:\n")
            await f.write("-" * 80 + "\n")
            await f.write(f"{command}\n")
            await f.write("-" * 80 + "\n")
    except Exception as e:
        print(f"\nWarning: Could not append command details to log file {log_file}: {e}")

    # Check result
    if process.returncode == 0:
        return True, None
    else:
        error_msg = stderr.decode() if stderr else "Validation failed"
        return False, error_msg


async def process_files(
    queue: asyncio.Queue,
    enable_csv_output: bool,
    pbar: tqdm,
    timeout: int,
    fix: bool,
    native_geometry_filter: bool = True,
    feature: str = None,
    feature_version: str = "1.0.0",
    predicate: str = "Any"
) -> None:
    """
    Consumer: processes validation files from the queue.
    
    Args:
        queue: Queue of (file, log_output_dir, asset_output_dir) tuples to process
        enable_csv_output: Whether to generate CSV output
        pbar: Main progress bar
        timeout: Timeout in seconds per file
        fix: Apply fixes for validation errors
        native_geometry_filter: If True, only run Omni:Geometry if native geometry detected
        feature: Feature name to validate against (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature (default: "1.0.0")
        predicate: Severity filter for feature validation (default: "Any")
    """
    global progress_lock, validation_stats
    
    while True:
        try:
            queue_item = await queue.get()
            if queue_item is None:  # Poison pill to stop consumer
                queue.task_done()
                break
            
            # Unpack the tuple: (file_path, log_output_dir, asset_output_dir)
            input_file, log_output_dir, asset_output_dir = queue_item
                
            try:
                success, error = await validate_file(
                    input_file,
                    log_output_dir,
                    enable_csv_output=enable_csv_output,
                    timeout=timeout,
                    fix=fix,
                    output_assets_dir=asset_output_dir,
                    native_geometry_filter=native_geometry_filter,
                    feature=feature,
                    feature_version=feature_version,
                    predicate=predicate
                )
                
                if success:
                    validation_stats['processed_files'] += 1
                elif error == "Timeout":
                    validation_stats['timed_out_files'] += 1
                    log_output_dir.mkdir(parents=True, exist_ok=True)
                    async with aiofiles.open(log_output_dir / "timed_out.log", 'a') as f:
                        await f.write(f"{input_file}\n")
                else:
                    validation_stats['failed_files'] += 1
                    log_output_dir.mkdir(parents=True, exist_ok=True)
                    async with aiofiles.open(log_output_dir / "validation_errors.log", 'a') as f:
                        await f.write(f"{input_file}: {error}\n")
                        
            except Exception as e:
                print(f"\nError processing {input_file}: {e}")
                validation_stats['failed_files'] += 1
                log_output_dir.mkdir(parents=True, exist_ok=True)
                async with aiofiles.open(log_output_dir / "validation_errors.log", 'a') as f:
                    await f.write(f"{input_file}: {str(e)}\n")
            finally:
                async with progress_lock:
                    pbar.update(1)
                queue.task_done()
                
        except Exception as e:
            print(f"\nConsumer error: {e}")


async def process_jobs_fine_grained(
    queue: asyncio.Queue,
    pbar: tqdm,
    timeout_per_rule: int,
    fix: bool,
    enable_csv_output: bool = False
) -> None:
    """
    Consumer: processes fine-grained validation jobs from the queue.
    
    In fine-grained mode, each job is a (file, rule, category, output_dir) tuple
    representing a single rule to validate on a single file.
    
    Args:
        queue: Queue of job tuples to process
        pbar: Progress bar to update
        timeout_per_rule: Timeout in seconds per rule
        fix: Apply fixes for validation errors
        enable_csv_output: Whether to generate CSV output for each rule
    """
    global progress_lock, validation_stats
    
    while True:
        try:
            queue_item = await queue.get()
            if queue_item is None:  # Poison pill
                queue.task_done()
                break
            
            # Fine-grained job: (file_path, rule, category, rules_output_dir, file_idx)
            input_file, rule, category, rules_dir, file_idx = queue_item
            
            try:
                result = await validate_single_rule(
                    input_file,
                    rule,
                    category,
                    rules_dir,
                    timeout=timeout_per_rule,
                    fix=fix,
                    enable_csv_output=enable_csv_output
                )
                
                # Store result for later aggregation
                # Results are stored in a global dict keyed by (file_idx, rule)
                fine_grained_results[(file_idx, rule)] = result
                
                if result.success:
                    validation_stats['processed_files'] += 1
                elif result.error_message and 'Timeout' in result.error_message:
                    validation_stats['timed_out_files'] += 1
                else:
                    validation_stats['failed_files'] += 1
                    
            except Exception as e:
                print(f"\nError processing {input_file} rule {rule}: {e}")
                validation_stats['failed_files'] += 1
                fine_grained_results[(file_idx, rule)] = RuleValidationResult(
                    rule=rule,
                    category=category,
                    file_path=input_file,
                    success=False,
                    error_message=str(e)
                )
            finally:
                async with progress_lock:
                    pbar.update(1)
                queue.task_done()
                
        except Exception as e:
            print(f"\nConsumer error: {e}")


# Global dict to store fine-grained results during processing
fine_grained_results: Dict[Tuple[int, str], RuleValidationResult] = {}


# ============================================================================
# SINGLE FILE VALIDATION
# ============================================================================

async def validate_single_file(
    input_file: Path,
    output_path: Path,
    enable_csv_output: bool = False,
    timeout: int = DEFAULT_TIMEOUT,
    fix: bool = False,
    output_assets_dir: Path = None,
    fine_grained: bool = False,
    num_concurrent: int = 8,
    timeout_per_rule: int = 600,
    native_geometry_filter: bool = True,
    feature: str = None,
    feature_version: str = "1.0.0",
    predicate: str = "Any"
) -> bool:
    """
    Validate a single USD file.
    
    Args:
        input_file: Path to the input USD file
        output_path: Output directory or file path for validation results
        enable_csv_output: Whether to generate CSV output
        timeout: Timeout in seconds (standard mode)
        fix: Apply fixes for validation errors
        output_assets_dir: Path for fixed assets (only used if fix=True)
                          Can be a directory (preserves filename) or specific file path (.usd/.usda/.usdc)
                          If file extension differs from input, automatically converts USD format
        fine_grained: Run each validation rule as a separate process
        num_concurrent: Max concurrent processes (fine-grained mode)
        timeout_per_rule: Timeout per rule in seconds (fine-grained mode)
        native_geometry_filter: If True, only run Omni:Geometry if native geometry detected.
                               If False, always run Omni:Geometry checks.
        feature: Feature name to validate against (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature (default: "1.0.0")
        predicate: Severity filter for feature validation (default: "Any")
        
    Returns:
        bool: True if validation succeeded
    """
    # Validate input file exists
    if not input_file.exists():
        print(f"Error: Input file does not exist: {input_file}")
        return False
    
    if not input_file.is_file():
        print(f"Error: Input path is not a file: {input_file}")
        return False
    
    # Determine output directory
    if output_path.is_dir() or not output_path.suffix:
        # Output is a directory
        output_dir = output_path
    else:
        # Output is a file path, use its parent directory
        output_dir = output_path.parent
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check for native geometry and determine if geometry checks should run
    has_native_geometry = check_for_native_geometry(input_file)
    # If filter is enabled, only include geometry if native geo present
    # If filter is disabled, always include geometry checks
    include_geometry = has_native_geometry if native_geometry_filter else True
    
    print(f"\nValidating single file:")
    print(f"  Input:           {input_file}")
    print(f"  Output:          {output_dir}")
    if feature:
        print(f"  Mode:            Feature ({feature}@{feature_version})")
    else:
        print(f"  Mode:            {'Fine-grained (per-rule)' if fine_grained else 'Standard'}")
    if fine_grained:
        print(f"  Concurrent:      {num_concurrent} processes")
        print(f"  Timeout/rule:    {timeout_per_rule}s")
    else:
        print(f"  Timeout:         {timeout}s")
    if feature:
        if predicate and predicate != 'Any':
            print(f"  Severity filter: {predicate}")
    else:
        print(f"  Native geometry: {'Yes' if has_native_geometry else 'No'}")
        if not native_geometry_filter:
            print(f"  Geometry check:  FORCED (--no-native-geometry-filter)")
        elif has_native_geometry:
            print(f"  Geometry check:  ENABLED")
        else:
            print(f"  Geometry check:  SKIPPED (no native geometry)")
    if fix:
        print(f"  Fix mode:        ENABLED")
        if output_assets_dir:
            print(f"  Fixed assets:    {output_assets_dir}")
    print("=" * 80)
    
    if fine_grained:
        # Fine-grained mode: run each rule as separate process
        success, results, timing = await validate_file_fine_grained(
            input_file,
            output_dir,
            num_concurrent=num_concurrent,
            timeout_per_rule=timeout_per_rule,
            fix=fix,
            include_geometry=include_geometry,
            enable_csv_output=enable_csv_output
        )
        
        # Print summary
        print(f"\n{'='*80}")
        print("FINE-GRAINED VALIDATION RESULTS")
        print(f"{'='*80}")
        print(f"Total rules:              {timing['num_rules']}")
        print(f"Overall duration:         {timing['overall_duration']:.3f}s")
        print(f"Sum of rule durations:    {timing['sum_rule_durations']:.3f}s")
        print(f"Parallelization speedup:  {timing['parallelization_efficiency']:.2f}x")
        
        # Show slowest rules
        sorted_results = sorted(results.values(), key=lambda r: r.duration, reverse=True)
        print(f"\nSlowest 5 rules:")
        for r in sorted_results[:5]:
            status = "[OK]" if r.success else "[FAIL]"
            print(f"  {status} {r.rule:<35} {r.duration:>8.3f}s")
        
        if success:
            print(f"\n[OK] All rules passed")
        else:
            failed = [r for r in results.values() if not r.success]
            print(f"\n[FAIL] {len(failed)} rule(s) failed:")
            for r in failed[:5]:
                print(f"    - {r.rule}: {r.error_message or 'See log for details'}")
        
        print(f"\nLog files:")
        print(f"  Summary:    {output_dir / f'{input_file.stem}.log'}")
        print(f"  Timing:     {output_dir / f'{input_file.stem}_timing.json'}")
        print(f"  Rule logs:  {output_dir / f'{input_file.stem}_rules/'}")
        
    else:
        # Standard mode: single Kit process for all categories
        success, error = await validate_file(
            input_file,
            output_dir,
            enable_csv_output=enable_csv_output,
            timeout=timeout,
            fix=fix,
            output_assets_dir=output_assets_dir,
            native_geometry_filter=native_geometry_filter,
            feature=feature,
            feature_version=feature_version,
            predicate=predicate
        )
        
        if success:
            print(f"\n[OK] Validation completed successfully")
            print(f"  Log file: {output_dir / f'{input_file.stem}.log'}")
            if enable_csv_output:
                print(f"  CSV file: {output_dir / f'{input_file.stem}.csv'}")
        else:
            print(f"\n[FAIL] Validation failed: {error}")
    
    return success


# ============================================================================
# DIRECTORY VALIDATION
# ============================================================================

def detect_filename_conflicts(files: List[Path]) -> set:
    """
    Detect files with the same name in different directories.
    
    Args:
        files: List of file paths to check
        
    Returns:
        Set of filenames (stems) that have conflicts
    """
    name_counts = defaultdict(int)
    for f in files:
        name_counts[f.stem] += 1
    return {name for name, count in name_counts.items() if count > 1}


def build_output_path_map(
    input_files: List[Path],
    input_base: Path,
    output_base: Path,
    conflicting_names: set
) -> Dict[Path, Path]:
    """
    Build a mapping from input files to their output paths.
    Uses flat structure by default, relative structure only for conflicts.
    
    Args:
        input_files: List of input file paths
        input_base: Base input directory
        output_base: Base output directory
        conflicting_names: Set of filenames that have conflicts
        
    Returns:
        Dict mapping input path -> output directory path
    """
    path_map = {}
    for input_file in input_files:
        if input_file.stem in conflicting_names:
            # Use relative path structure for conflicting names
            rel_path = input_file.parent.relative_to(input_base)
            output_dir = output_base / rel_path
        else:
            # Use flat structure for unique names
            output_dir = output_base
        path_map[input_file] = output_dir
    return path_map


async def validate_files_in_dir(
    input_path: Path,
    output_path: Path,
    input_glob: List[str] = ["*.usdc", "*.usda", "*.usd"],
    recursive: bool = False,
    enable_csv_output: bool = False,
    num_concurrent: int = 10,
    timeout: int = DEFAULT_TIMEOUT,
    skip_existing: bool = False,
    fix: bool = False,
    output_assets_dir: Path = None,
    fine_grained: bool = False,
    timeout_per_rule: int = 600,
    native_geometry_filter: bool = True,
    feature: str = None,
    feature_version: str = "1.0.0",
    predicate: str = "Any"
) -> None:
    """
    Validate all USD files in a directory using concurrent processing.
    
    Args:
        input_path: Directory containing input USD files
        output_path: Directory to save validation results
        input_glob: Glob patterns to match input files
        recursive: Whether to search recursively
        enable_csv_output: Whether to generate CSV output
        num_concurrent: Number of concurrent validation processes (global limit)
        timeout: Timeout in seconds per file (standard mode)
        skip_existing: Skip files that already have validation results
        fix: Apply fixes for validation errors
        output_assets_dir: Directory to copy fixed assets, preserves filenames (only used if fix=True)
        fine_grained: Run each validation rule as a separate process
        timeout_per_rule: Timeout per rule in seconds (fine-grained mode)
        native_geometry_filter: If True, only run Omni:Geometry if native geometry detected.
                               If False, always run Omni:Geometry checks.
        feature: Feature name to validate against (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature (default: "1.0.0")
        predicate: Severity filter for feature validation (default: "Any")
    """
    global progress_bar, validation_stats, fine_grained_results
    
    # Reset progress tracking
    progress_bar = None
    validation_stats['start_time'] = time.time()
    validation_stats['processed_files'] = 0
    validation_stats['failed_files'] = 0
    validation_stats['timed_out_files'] = 0
    validation_stats['skipped_files'] = 0
    fine_grained_results.clear()
    
    # Convert single pattern to list
    if isinstance(input_glob, str):
        input_glob = [input_glob]
    
    # Find all matching files
    all_files = []
    
    for pattern in input_glob:
        if recursive:
            all_files.extend(list(input_path.rglob(pattern)))
        else:
            all_files.extend(list(input_path.glob(pattern)))
    
    # Filter to only actual files
    all_files = [f for f in all_files if f.is_file()]
    
    # Detect filename conflicts upfront
    conflicting_names = detect_filename_conflicts(all_files)
    if conflicting_names:
        print(f"Note: {len(conflicting_names)} filename(s) appear in multiple directories.")
        print(f"      Using relative path structure for: {', '.join(sorted(conflicting_names))}")
    
    # Build output path mappings for logs and fixed assets
    log_path_map = build_output_path_map(all_files, input_path, output_path, conflicting_names)
    asset_path_map = None
    if fix and output_assets_dir:
        asset_path_map = build_output_path_map(all_files, input_path, output_assets_dir, conflicting_names)
    
    # Filter out existing results if skip_existing is True
    input_files = []
    for file in all_files:
        if skip_existing:
            log_dir = log_path_map[file]
            
            # Check differently based on fine-grained vs standard mode
            if fine_grained:
                # In fine-grained mode, check for _rules directory, all rule logs, and CSV
                rules_dir = log_dir / f"{file.stem}_rules"
                csv_exists = (log_dir / f"{file.stem}.csv").exists() if enable_csv_output else True
                
                if rules_dir.is_dir() and csv_exists:
                    # Check if all expected rule logs exist
                    categories = DEFAULT_VALIDATION_CATEGORIES.copy()
                    # Check for native geometry to determine if we should include Omni:Geometry
                    has_native_geometry = check_for_native_geometry(file)
                    include_geometry = has_native_geometry if native_geometry_filter else True
                    if include_geometry:
                        categories.append('Omni:Geometry')
                    
                    expected_rules = get_rules_for_categories(categories, include_geometry)
                    all_rules_exist = True
                    incomplete_rules = []
                    
                    for rule_name, _ in expected_rules:
                        rule_log = rules_dir / f"{rule_name}.log"
                        if not rule_log.exists():
                            all_rules_exist = False
                            incomplete_rules.append(rule_name)
                    
                    if all_rules_exist:
                        validation_stats['skipped_files'] += 1
                        continue
                    elif incomplete_rules:
                        print(f"  Incomplete validation for {file.name} - missing {len(incomplete_rules)} rule(s): {', '.join(incomplete_rules[:3])}{'...' if len(incomplete_rules) > 3 else ''}")
                elif not csv_exists:
                    print(f"  Missing CSV for {file.name} - will regenerate")
            else:
                # In standard mode, check for main log and CSV
                log_exists = (log_dir / f"{file.stem}.log").exists()
                csv_exists = (log_dir / f"{file.stem}.csv").exists() if enable_csv_output else True
                if log_exists and csv_exists:
                    validation_stats['skipped_files'] += 1
                    continue
                    
        input_files.append(file)
    
    total_files = len(input_files)
    validation_stats['total_files'] = total_files + validation_stats['skipped_files']
    
    if total_files == 0:
        print("No files to process")
        if validation_stats['skipped_files'] > 0:
            print(f"Skipped {validation_stats['skipped_files']} existing validations")
        return
    
    # Verify Kit and validation paths
    if not Path(KIT_PATH).exists():
        print(f"Kit path does not exist: {KIT_PATH}")
        return
    
    if not Path(VALIDATION_PATH).exists():
        print(f"Validation path does not exist: {VALIDATION_PATH}")
        return

    print(f"Found {total_files} files to validate")
    if validation_stats['skipped_files'] > 0:
        print(f"Skipping {validation_stats['skipped_files']} existing validations")
    print(f"Using {num_concurrent} concurrent processes")
    if feature:
        print(f"Mode: Feature ({feature}@{feature_version})")
        if predicate and predicate != 'Any':
            print(f"Severity filter: {predicate}")
    else:
        print(f"Mode: {'Fine-grained (per-rule)' if fine_grained else 'Standard'}")
    print()
    
    if fine_grained:
        # Fine-grained mode: expand files to (file, rule) jobs
        await validate_files_fine_grained(
            input_files, log_path_map, num_concurrent, 
            timeout_per_rule, fix, native_geometry_filter, enable_csv_output
        )
    else:
        # Standard mode: one job per file
        # Create main progress bar
        progress_bar = tqdm(
            total=total_files,
            desc="Validating",
            leave=True,
            ncols=100,
            bar_format='{desc}: {percentage:3.0f}%|{bar:40}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
        )
        
        # Create queue and consumer tasks
        queue = asyncio.Queue()
        consumers = [
            asyncio.create_task(
                process_files(queue, enable_csv_output, progress_bar, timeout, fix, native_geometry_filter, feature, feature_version, predicate)
            )
            for _ in range(num_concurrent)
        ]
        
        # Add files to queue with their specific output paths
        for file in input_files:
            log_output_dir = log_path_map[file]
            asset_output_dir = asset_path_map[file] if asset_path_map else None
            await queue.put((file, log_output_dir, asset_output_dir))
        
        # Add poison pills to stop consumers
        for _ in range(num_concurrent):
            await queue.put(None)
        
        # Wait for all tasks to complete
        await queue.join()
        await asyncio.gather(*consumers)
        
        # Clean up progress bar
        if progress_bar:
            progress_bar.close()
            progress_bar = None
    
    validation_stats['end_time'] = time.time()


async def validate_files_fine_grained(
    input_files: List[Path],
    log_path_map: Dict[Path, Path],
    num_concurrent: int,
    timeout_per_rule: int,
    fix: bool,
    native_geometry_filter: bool = True,
    enable_csv_output: bool = False
) -> None:
    """
    Validate files in fine-grained mode (each rule as a separate process).
    
    This expands each file into multiple jobs (one per rule) and processes
    them with a global concurrency limit.
    
    Args:
        input_files: List of files to validate
        log_path_map: Mapping from input files to output directories
        num_concurrent: Global concurrent process limit
        timeout_per_rule: Timeout per rule in seconds
        fix: Apply fixes for validation errors
        native_geometry_filter: If True, only run Omni:Geometry if native geometry detected.
                               If False, always run Omni:Geometry checks.
        enable_csv_output: Whether to generate CSV output for each rule
    """
    global progress_bar, fine_grained_results
    
    # Check native geometry only if filter is enabled
    file_geometry = {}
    if native_geometry_filter:
        print("Checking files for native geometry...")
        for file in input_files:
            file_geometry[file] = check_for_native_geometry(file)
    else:
        # Filter disabled: skip geometry check, assume we always run geometry rules
        for file in input_files:
            file_geometry[file] = True  # Assume True so geometry rules are included
    
    # Build list of all jobs: (file, rule, category, output_dir, file_idx)
    jobs = []
    file_rule_counts = {}  # Track how many rules per file for aggregation
    
    for file_idx, file in enumerate(input_files):
        has_native_geometry = file_geometry[file]
        # If filter enabled, only include geometry if native geo present
        # If filter disabled, always include geometry
        include_geometry = has_native_geometry if native_geometry_filter else True
        categories = DEFAULT_VALIDATION_CATEGORIES.copy()
        if include_geometry:
            categories.append('Omni:Geometry')
        
        rules = get_rules_for_categories(categories, include_geometry)
        file_rule_counts[file_idx] = len(rules)
        
        # Create rules subdirectory for this file
        output_dir = log_path_map[file]
        rules_dir = output_dir / f"{file.stem}_rules"
        
        for rule, category in rules:
            jobs.append((file, rule, category, rules_dir, file_idx))
    
    total_jobs = len(jobs)
    print(f"Expanded to {total_jobs} rule jobs across {len(input_files)} files")
    print(f"Average {total_jobs/len(input_files):.1f} rules per file")
    print()
    
    # Create progress bar for jobs
    progress_bar = tqdm(
        total=total_jobs,
        desc="Validating rules",
        leave=True,
        ncols=100,
        bar_format='{desc}: {percentage:3.0f}%|{bar:40}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
    )
    
    # Create queue and consumer tasks
    queue = asyncio.Queue()
    consumers = [
        asyncio.create_task(
            process_jobs_fine_grained(queue, progress_bar, timeout_per_rule, fix, enable_csv_output)
        )
        for _ in range(num_concurrent)
    ]
    
    # Add all jobs to queue
    for job in jobs:
        await queue.put(job)
    
    # Add poison pills
    for _ in range(num_concurrent):
        await queue.put(None)
    
    # Wait for all tasks to complete
    await queue.join()
    await asyncio.gather(*consumers)
    
    # Clean up progress bar
    if progress_bar:
        progress_bar.close()
        progress_bar = None
    
    # Now aggregate results per file and create summary logs
    print("\nAggregating results per file...")
    
    for file_idx, file in enumerate(input_files):
        output_dir = log_path_map[file]
        has_native_geometry = file_geometry[file]
        include_geometry = has_native_geometry if native_geometry_filter else True
        
        # Collect results for this file
        file_results = {}
        for (idx, rule), result in fine_grained_results.items():
            if idx == file_idx:
                file_results[rule] = result
        
        if file_results:
            # Calculate timing summary
            overall_duration = sum(r.duration for r in file_results.values())
            timing_summary = {
                'overall_duration': overall_duration,
                'sum_rule_durations': overall_duration,
                'parallelization_efficiency': 1.0,  # Calculated differently in dir mode
                'num_rules': len(file_results),
                'num_concurrent': num_concurrent,
            }
            
            # Write timing JSON
            timing_file = output_dir / f"{file.stem}_timing.json"
            timing_data = {
                'file': str(file),
                'timing': timing_summary,
                'rules': {rule: r.to_dict() for rule, r in file_results.items()}
            }
            try:
                output_dir.mkdir(parents=True, exist_ok=True)
                with open(timing_file, 'w', encoding='utf-8') as f:
                    json.dump(timing_data, f, indent=2)
            except Exception as e:
                print(f"Warning: Could not write timing file for {file.stem}: {e}")
            
            # Create aggregated summary log
            await create_aggregated_summary(
                file, output_dir, file_results, timing_summary, include_geometry
            )
    
    # Print summary statistics
    print_validation_summary()


def print_validation_summary() -> None:
    """Print validation statistics summary."""
    print("\n" + "=" * 80)
    print("VALIDATION SUMMARY")
    print("=" * 80)
    
    total = validation_stats['total_files']
    processed = validation_stats['processed_files']
    skipped = validation_stats['skipped_files']
    failed = validation_stats['failed_files']
    timed_out = validation_stats['timed_out_files']
    
    print(f"Total files:          {total}")
    print(f"Successfully validated: {processed}")
    print(f"Skipped (existing):   {skipped}")
    print(f"Failed:               {failed}")
    print(f"Timed out:            {timed_out}")
    
    if validation_stats['start_time'] and validation_stats['end_time']:
        elapsed = validation_stats['end_time'] - validation_stats['start_time']
        print(f"\nTotal time:           {elapsed:.2f} seconds")
        if processed > 0:
            avg_time = elapsed / processed
            print(f"Average per file:     {avg_time:.2f} seconds")
    
    print("=" * 80)


async def generate_validation_report(
    output_dir: Path,
    report_format: str = 'text',
    input_path: Path = None,
    validator_version: str = None,
    so_validator_version: str = None,
    kit_path: str = None,
    timeout: int = None,
    num_concurrent: int = None,
    fix_enabled: bool = False,
    recursive: bool = False,
    fine_grained: bool = False,
    native_geometry_filter: bool = True,
    feature: str = None,
    feature_version: str = None,
    predicate: str = None
) -> None:
    """
    Generate comprehensive validation report from all log files.
    
    Args:
        output_dir: Directory containing validation log files
        report_format: Output format ('text' or 'csv')
        input_path: Input path that was validated
        validator_version: Asset validator version used
        so_validator_version: Scene Optimizer validators version used
        kit_path: Kit executable path used
        timeout: Timeout setting used
        num_concurrent: Number of concurrent processes used
        fix_enabled: Whether fix mode was enabled
        recursive: Whether recursive mode was used
        fine_grained: Whether fine-grained mode was used
        native_geometry_filter: Whether native geometry filtering was enabled
        feature: Feature name used for validation (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature used
        predicate: Severity filter used for feature validation
    """
    print("\n" + "=" * 80)
    print("GENERATING VALIDATION REPORT")
    print("=" * 80)
    print(f"Report directory: {output_dir}")
    
    report_file = output_dir / "validation_report.txt"
    error_file = output_dir / "validation_errors_summary.txt"
    warning_file = output_dir / "validation_warnings_summary.txt"
    
    # Aggregate results from all log files
    total_rule_results = defaultdict(lambda: {'Failures': 0, 'Warnings': 0, 'Errors': 0, 'Infos': 0})
    total_severity = defaultdict(int)
    total_rule_timings = defaultdict(list)  # Store all timings per rule for aggregation
    total_validation_time = 0.0
    rule_fixes = defaultdict(int)
    file_summaries = []
    total_fixes = 0
    timeouts = []  # Track all timeouts: (file, rule, timeout_duration, category)
    
    if fine_grained:
        # Fine-grained mode: look for *_rules/ directories and aggregate their contents
        # Each _rules directory contains per-rule logs for a single USD file
        rules_dirs = [d for d in output_dir.iterdir() if d.is_dir() and d.name.endswith('_rules')]
        
        # Also find main file logs (not in _rules directories)
        main_log_files = [f for f in output_dir.glob("*.log") 
                         if f.name not in ['validation_errors.log', 'timed_out.log']]
        
        print(f"Fine-grained mode: Found {len(rules_dirs)} rule directories and {len(main_log_files)} main log files")
        
        for rules_dir in rules_dirs:
            # Extract the base filename from the _rules directory name
            base_name = rules_dir.name[:-6]  # Remove '_rules' suffix
            
            # Try to find the main log file for this USD file (for native geometry info)
            main_log = output_dir / f"{base_name}.log"
            
            # Initialize aggregated results for this file
            file_rule_results = defaultdict(lambda: {'Failures': 0, 'Warnings': 0, 'Errors': 0, 'Infos': 0})
            file_severity_totals = defaultdict(int)
            file_fixes = 0
            native_geometry = 'Unknown'
            omni_geometry_check = 'Unknown'
            
            # Get native geometry info from main log if it exists
            if main_log.exists():
                exec_details = extract_validation_execution_details(str(main_log))
                native_geometry = exec_details['native_geometry']
                omni_geometry_check = exec_details['omni_geometry_check']
            
            # Process each rule log in the _rules directory
            rule_logs = list(rules_dir.glob("*.log"))
            file_rule_timings = {}
            file_total_time = 0.0
            
            for rule_log in rule_logs:
                try:
                    with open(rule_log, 'r') as f:
                        content = f.read()
                    
                    # Parse validation results from this rule's log
                    rule_results, severity_totals = parse_summary_section(content)
                    
                    # Parse timing data from this rule's log
                    rule_timings, rule_total = parse_timing_section(content)
                    for rule, timing in rule_timings.items():
                        file_rule_timings[rule] = timing
                        total_rule_timings[rule].append(timing)
                    file_total_time += rule_total
                    
                    # Aggregate into file results
                    for rule, counts in rule_results.items():
                        for severity, count in counts.items():
                            file_rule_results[rule][severity] += count
                            total_rule_results[rule][severity] += count
                    
                    for severity, count in severity_totals.items():
                        file_severity_totals[severity] += count
                        total_severity[severity] += count
                    
                    # Process fixes
                    fix_data = process_log_file_for_fixes(str(rule_log))
                    if fix_data:
                        file_fixes += len(fix_data)
                        total_fixes += len(fix_data)
                        
                except Exception as e:
                    print(f"Error processing rule log {rule_log}: {e}")
            
            total_validation_time += file_total_time
            
            # Check for timeouts by reading the timing JSON file
            timing_json = output_dir / f"{base_name}_timing.json"
            if timing_json.exists():
                try:
                    with open(timing_json, 'r', encoding='utf-8') as f:
                        timing_data = json.load(f)
                    
                    # Check each rule for timeout
                    for rule_name, rule_data in timing_data.get('rules', {}).items():
                        if rule_data.get('error_message') and 'Timeout' in rule_data['error_message']:
                            # Extract timeout duration from error message (e.g., "Timeout after 600s")
                            timeout_msg = rule_data['error_message']
                            timeout_duration = rule_data.get('duration', 0)
                            category = rule_data.get('category', 'Unknown')
                            timeouts.append({
                                'file': base_name,
                                'rule': rule_name,
                                'timeout_duration': timeout_duration,
                                'category': category,
                                'message': timeout_msg
                            })
                except Exception as e:
                    print(f"Warning: Could not read timing JSON {timing_json}: {e}")
            
            # Create file summary
            file_summary = {
                'file': base_name,
                'rules': dict(file_rule_results),
                'severity': dict(file_severity_totals),
                'fixes': file_fixes,
                'native_geometry': native_geometry,
                'omni_geometry_check': omni_geometry_check,
                'timings': file_rule_timings,
                'total_time': file_total_time
            }
            file_summaries.append(file_summary)
        
        print(f"Processed {len(file_summaries)} USD files from fine-grained validation")
    else:
        # Standard mode: each .log file is a separate file validation
        # Search recursively to find logs in subdirectories (used for conflicting filenames)
        log_files = list(output_dir.rglob("*.log"))
        
        # Filter out logs that are inside _rules directories (fine-grained rule logs)
        # Check if any parent directory ends with _rules (fine-grained pattern)
        log_files = [f for f in log_files if not any(p.name.endswith('_rules') for p in f.parents)]
        
        # Exclude .kit.log files left by optimize.py / cad_convert.py — these are Kit
        # subprocess logs, not validation results. Without this filter, a file like
        # "model.kit.log" appears in reports as "model.kit" (via Path.stem).
        log_files = [f for f in log_files if not f.name.endswith('.kit.log')]
        
        print(f"Found {len(log_files)} log files in {output_dir}")
        print(f"Processing {len(log_files)} log files...")
        
        for log_file in log_files:
            if log_file.name in ['validation_errors.log', 'timed_out.log']:
                continue
                
            try:
                with open(log_file, 'r') as f:
                    content = f.read()
                    
                # Parse validation results
                rule_results, severity_totals = parse_summary_section(content)
                
                # Parse timing data from Kit log
                rule_timings, file_total_time = parse_timing_section(content)
                total_validation_time += file_total_time
                
                # Aggregate rule timings
                for rule, timing in rule_timings.items():
                    total_rule_timings[rule].append(timing)
                
                # Aggregate rule results
                for rule, counts in rule_results.items():
                    for severity, count in counts.items():
                        total_rule_results[rule][severity] += count
                
                # Aggregate severity totals
                for severity, count in severity_totals.items():
                    total_severity[severity] += count
                
                # Process fixes
                fix_data = process_log_file_for_fixes(str(log_file))
                file_fixes = len(fix_data)
                if file_fixes > 0:
                    total_fixes += file_fixes
                
                # Extract execution details
                exec_details = extract_validation_execution_details(str(log_file))
                
                # Create file summary
                file_summary = {
                    'file': log_file.stem,
                    'rules': rule_results,
                    'severity': severity_totals,
                    'fixes': file_fixes,
                    'native_geometry': exec_details['native_geometry'],
                    'omni_geometry_check': exec_details['omni_geometry_check'],
                    'timings': rule_timings,
                    'total_time': file_total_time
                }
                file_summaries.append(file_summary)
                
                # Check for timeout in standard mode
                # In standard mode, timeouts are indicated by:
                # 1. Exit code != 0 in VALIDATION EXECUTION DETAILS
                # 2. Missing "Total Time:" in the log (validation didn't complete)
                if 'Exit code:' in content:
                    # Check if validation completed successfully
                    has_total_time = 'Total Time:' in content
                    exit_code_match = re.search(r'Exit code:\s+(-?\d+)', content)
                    
                    if exit_code_match:
                        exit_code = int(exit_code_match.group(1))
                        # Exit code -1 or missing Total Time suggests timeout
                        if exit_code != 0 and not has_total_time:
                            # This was likely a timeout in standard mode
                            # We don't have per-rule granularity, so report it as whole-file timeout
                            timeouts.append({
                                'file': log_file.stem,
                                'rule': 'ALL_RULES',
                                'timeout_duration': file_total_time if file_total_time > 0 else timeout or 0,
                                'category': 'Standard Mode',
                                'message': f'File-level timeout (standard mode, exit code: {exit_code})'
                            })
                
            except Exception as e:
                print(f"Error processing {log_file}: {e}")
    
    # Write comprehensive report
    with open(report_file, 'w', encoding='utf-8') as f:
        f.write("=" * 80 + "\n")
        f.write("USD ASSET VALIDATION REPORT\n")
        f.write("=" * 80 + "\n\n")
        
        # Validation configuration and environment
        f.write("VALIDATION CONFIGURATION\n")
        f.write("-" * 80 + "\n")
        f.write(f"Report generated:         {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        if validator_version:
            f.write(f"Validator version:        {validator_version}\n")
        if so_validator_version:
            f.write(f"SO Validator version:     omni.scene.optimizer.validators-{so_validator_version}\n")
        if kit_path:
            f.write(f"Kit path:                 {kit_path}\n")
        if input_path:
            f.write(f"Input path:               {input_path}\n")
        f.write(f"Output directory:         {output_dir}\n")
        if timeout:
            f.write(f"Timeout per file:         {timeout}s\n")
        if num_concurrent:
            f.write(f"Concurrent processes:     {num_concurrent}\n")
        f.write(f"Fix mode:                 {'ENABLED' if fix_enabled else 'DISABLED'}\n")
        if recursive is not None:
            f.write(f"Recursive mode:           {'ENABLED' if recursive else 'DISABLED'}\n")
        
        # Show validation mode
        if feature:
            f.write(f"Validation mode:          FEATURE ({feature}@{feature_version})\n")
            if predicate and predicate != 'Any':
                f.write(f"Severity filter:          {predicate}\n")
        elif fine_grained:
            f.write(f"Validation mode:          FINE-GRAINED (per-rule timing)\n")
        else:
            f.write(f"Validation mode:          STANDARD (category-based)\n")
        
        f.write(f"Platform:                 {get_windows_version()}\n")
        f.write(f"Python version:           {sys.version.split()[0]}\n")
        f.write(f"USD version:              {Usd.GetVersion()}\n")
        
        # Command template
        f.write("\nVALIDATION COMMAND TEMPLATE:\n")
        f.write("-" * 80 + "\n")
        if kit_path and validator_version:
            cmd_template = f'"{kit_path}" --enable "{validator_version}" '
            if so_validator_version:
                cmd_template += f'--enable "omni.scene.optimizer.validators-{so_validator_version}" '
            cmd_template += (
                '--enable "omni.usd_resolver" --enable omni.kit.pip_archive '
                '--/log/file="<log_file>" --/log/fileLogLevel=verbose --exec "<validator_script> '
                '--no-variants '
            )
            if fix_enabled:
                cmd_template += '-f '
            
            if feature:
                # Feature mode command
                cmd_template += f'--feature {feature}@{feature_version} '
                if predicate and predicate != 'Any':
                    cmd_template += f'--predicate {predicate} '
                cmd_template += '<input_file>"'
                f.write(f"{cmd_template}\n\n")
                f.write(f"Note: Feature validation uses rules defined by '{feature}' feature.\n")
            else:
                # Category mode command
                cmd_template += (
                    '-c Basic -c Usd:Performance -c Usd:Schema -c Omni:Material -c Omni:Layout '
                    '-c Omni:Basic [-c Omni:Geometry] <input_file>"'
                )
                f.write(f"{cmd_template}\n\n")
                if native_geometry_filter:
                    f.write("Note: -c Omni:Geometry is conditionally enabled only for files with native\n")
                    f.write("      geometry. See 'Omni:Geometry check' in per-file results below and\n")
                    f.write("      individual log files for exact commands executed.\n")
                else:
                    f.write("Note: Geometry checks are always enabled (--no-native-geometry-filter).\n")
        else:
            f.write("Command template not available\n")
        f.write("\n")
        
        # Overall statistics
        f.write("OVERALL STATISTICS\n")
        f.write("-" * 80 + "\n")
        f.write(f"Total files validated:    {len(file_summaries)}\n")
        f.write(f"Total successful fixes:   {total_fixes}\n")
        
        # Add timing information if available
        if validation_stats['start_time'] and validation_stats['end_time']:
            elapsed = validation_stats['end_time'] - validation_stats['start_time']
            f.write(f"Total elapsed time:       {elapsed:.2f}s\n")
            if validation_stats['processed_files'] > 0:
                avg_time = elapsed / validation_stats['processed_files']
                f.write(f"Average time per file:    {avg_time:.2f}s\n")
        
        if validation_stats['skipped_files'] > 0:
            f.write(f"Skipped files:            {validation_stats['skipped_files']}\n")
        if validation_stats['failed_files'] > 0:
            f.write(f"Failed files:             {validation_stats['failed_files']}\n")
        if validation_stats['timed_out_files'] > 0:
            f.write(f"Timed out files:          {validation_stats['timed_out_files']}\n")
        f.write("\n")
        
        # Total summary per rule
        f.write("SUMMARY BY VALIDATION RULE\n")
        f.write("-" * 80 + "\n")
        for rule, counts in sorted(total_rule_results.items()):
            f.write(
                f"{rule}: {counts['Failures']} Failures / "
                f"{counts['Warnings']} Warnings / "
                f"{counts['Errors']} Errors / "
                f"{counts['Infos']} Infos\n"
            )
        
        # Total summary per severity
        f.write("\nSUMMARY BY SEVERITY\n")
        f.write("-" * 80 + "\n")
        for severity in ['Failures', 'Warnings', 'Errors', 'Infos']:
            if severity in total_severity:
                f.write(f"{severity}: {total_severity[severity]}\n")
        
        # Timing summary (aggregated across all files)
        if total_rule_timings:
            f.write("\nTIMING SUMMARY (aggregated across all files)\n")
            f.write("-" * 80 + "\n")
            f.write(f"Total validation time: {total_validation_time:.3f}s\n\n")
            
            # Calculate sum of times per rule across all files
            rule_total_times = {rule: sum(times) for rule, times in total_rule_timings.items()}
            sorted_rules = sorted(rule_total_times.items(), key=lambda x: x[1], reverse=True)
            
            # Show top 15 slowest rules (>= 0.01s total)
            slow_rules = [(r, t) for r, t in sorted_rules if t >= 0.01]
            if slow_rules:
                f.write("Slowest rules (sum across all files):\n")
                for rule, total_time in slow_rules[:15]:
                    count = len(total_rule_timings[rule])
                    avg_time = total_time / count if count > 0 else 0
                    f.write(f"  {rule}: {total_time:.3f}s total ({count} files, {avg_time:.3f}s avg)\n")
        
        # Timeout section
        if timeouts:
            f.write("\n\nTIMEOUT SUMMARY\n")
            f.write("-" * 80 + "\n")
            if fine_grained:
                f.write(f"Total timed out rules:    {len(timeouts)}\n")
            else:
                f.write(f"Total timed out files:    {len(timeouts)}\n")
            f.write("\n")
            
            # Group timeouts by file
            timeouts_by_file = defaultdict(list)
            for timeout in timeouts:
                timeouts_by_file[timeout['file']].append(timeout)
            
            f.write("Timeouts by file:\n")
            for file_name in sorted(timeouts_by_file.keys()):
                file_timeouts = timeouts_by_file[file_name]
                f.write(f"\n  File: {file_name} ({len(file_timeouts)} timeout(s))\n")
                for t in sorted(file_timeouts, key=lambda x: x['timeout_duration'], reverse=True):
                    if t['rule'] == 'ALL_RULES':
                        # Standard mode: whole-file timeout
                        f.write(f"    [FAIL] TIMEOUT (standard mode)           {t['timeout_duration']:>8.3f}s\n")
                    else:
                        # Fine-grained mode: per-rule timeout
                        f.write(f"    [FAIL] {t['rule']:<35} {t['timeout_duration']:>8.3f}s ({t['category']})\n")
                    f.write(f"      {t['message']}\n")
            
            # Show most frequently timed out rules (only for fine-grained mode)
            if fine_grained:
                timeout_rule_counts = defaultdict(int)
                for t in timeouts:
                    if t['rule'] != 'ALL_RULES':  # Exclude standard mode entries
                        timeout_rule_counts[t['rule']] += 1
                
                if timeout_rule_counts:
                    f.write("\n\nMost frequently timed out rules:\n")
                    sorted_timeout_rules = sorted(timeout_rule_counts.items(), key=lambda x: x[1], reverse=True)
                    for rule, count in sorted_timeout_rules[:10]:
                        f.write(f"  {rule}: {count} file(s)\n")
        
        # Per-file summaries
        f.write("\n\nDETAILED FILE RESULTS\n")
        f.write("=" * 80 + "\n")
        
        for summary in file_summaries:
            f.write(f"\nFile: {summary['file']}\n")
            f.write("-" * 80 + "\n")
            f.write(f"  Native geometry:      {summary.get('native_geometry', 'Unknown')}\n")
            f.write(f"  Omni:Geometry check:  {summary.get('omni_geometry_check', 'Unknown')}\n")
            
            # Add timing info if available
            if summary.get('total_time', 0) > 0:
                f.write(f"  Total validation time: {summary['total_time']:.3f}s\n")
            
            f.write("\n")
            
            # Show issues
            if summary['rules']:
                for rule, counts in summary['rules'].items():
                    if any(counts.values()):
                        f.write(
                            f"  {rule}: {counts['Failures']}F / "
                            f"{counts['Warnings']}W / "
                            f"{counts['Errors']}E / "
                            f"{counts['Infos']}I\n"
                        )
            else:
                f.write("  No issues found\n")
            
            if summary['fixes'] > 0:
                f.write(f"  Successful fixes: {summary['fixes']}\n")
            
            # Show timing breakdown for slowest rules (if available)
            if summary.get('timings'):
                sorted_timings = sorted(summary['timings'].items(), key=lambda x: x[1], reverse=True)
                # Only show rules that took > 0.01s
                slow_rules = [(r, t) for r, t in sorted_timings if t >= 0.01]
                if slow_rules:
                    f.write("\n  Time per rule (>= 0.01s):\n")
                    for rule, time_sec in slow_rules[:10]:  # Top 10 slowest
                        f.write(f"    {rule}: {time_sec:.3f}s\n")
    
    print(f"\nValidation report saved to: {report_file}")
    print(f"Total files processed: {len(file_summaries)}")
    print(f"Total issues found: {sum(total_severity.values())}")
    print(f"Total successful fixes: {total_fixes}")
    print("=" * 80)


def setup_paths_from_config(kit_path: str, validator_version: str = None, so_validator_version: str = None, release_dir: str = None) -> bool:
    """
    Set up Kit and validation paths from configuration.
    
    Args:
        kit_path: Path to Kit executable
        validator_version: Version of the asset validator (e.g., "1.7.1")
        so_validator_version: Version of the scene optimizer validators (e.g., "109.0.2")
        release_dir: Kit release directory (optional, will be derived from kit_path if not provided)
        
    Returns:
        bool: True if paths were successfully set up
    """
    global KIT_PATH, VALIDATION_PATH, VALIDATOR_VERSION, SO_VALIDATOR_VERSION
    
    kit_path_obj = Path(kit_path)
    
    if not kit_path_obj.exists():
        print(f"Error: Kit path does not exist: {kit_path}")
        return False
    
    KIT_PATH = str(kit_path_obj)
    
    # Determine release directory
    if release_dir:
        release_dir_obj = Path(release_dir)
    else:
        # Derive from kit path: /path/to/release/kit/kit.exe -> /path/to/release
        release_dir_obj = kit_path_obj.parent.parent
    
    # If validator version not provided, try to auto-detect
    if not validator_version:
        # Try to find validator in typical locations
        extscache = release_dir_obj / "extscache"
        
        if extscache.exists():
            validator_dirs = list(extscache.glob("omni.asset_validator.core-*"))
            if validator_dirs:
                # Use the first one found
                validator_dir = validator_dirs[0]
                validator_version = validator_dir.name.replace("omni.asset_validator.core-", "")
    
    if not validator_version:
        print("Error: Could not determine validator version. Please specify --validator_version")
        print(f"Searched in: {release_dir_obj / 'extscache'}")
        return False
    
    # Construct validation path
    validation_path = release_dir_obj / f"extscache/omni.asset_validator.core-{validator_version}/scripts/omni_asset_validator.py"
    
    if not validation_path.exists():
        print(f"Error: Validation script not found at: {validation_path}")
        return False
    
    VALIDATION_PATH = str(validation_path)
    VALIDATOR_VERSION = f"omni.asset_validator.core-{validator_version}"
    
    # Set Scene Optimizer Validators version if provided
    if so_validator_version:
        SO_VALIDATOR_VERSION = so_validator_version
    
    return True


def load_validation_config(config_path: Path) -> dict:
    """
    Load validation configuration from YAML file.
    
    Returns:
        dict: Configuration dictionary
    """
    try:
        import yaml
    except ImportError:
        print("Error: PyYAML not installed. Install with: pip install pyyaml")
        raise
    
    if not config_path.exists():
        raise FileNotFoundError(f"Config file not found: {config_path}")
    
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    
    return config.get('validation', {})


def apply_config_to_args(args, config: dict) -> None:
    """
    Apply config values to args, with command-line args taking precedence.
    """
    # Only apply config values if not set via command line
    if not args.kit_path and 'kit_path' in config:
        args.kit_path = config['kit_path']
    
    if not args.validator_version and 'validator_version' in config:
        args.validator_version = config['validator_version']
    
    if not args.so_validator_version and 'so_validator_version' in config:
        args.so_validator_version = config['so_validator_version']
    
    # Feature mode from config
    if config.get('mode') == 'feature' and 'feature' in config:
        if not hasattr(args, 'feature') or not args.feature:
            args.feature = config['feature'].get('name')
            if not hasattr(args, 'feature_version'):
                args.feature_version = config['feature'].get('version', '1.0.0')
            if not hasattr(args, 'predicate'):
                args.predicate = config['feature'].get('predicate', 'Any')
    
    # Fine-grained mode from config
    if config.get('mode') == 'fine-grained' and not args.fine_grained:
        args.fine_grained = True
    
    # Other settings (only if not explicitly set)
    if 'num_concurrent' in config and args.num_concurrent == 10:  # 10 is default
        args.num_concurrent = config['num_concurrent']
    
    if 'timeout' in config and args.timeout == DEFAULT_TIMEOUT:
        args.timeout = config['timeout']
    
    if 'skip_existing' in config and not args.skip_existing:
        args.skip_existing = config['skip_existing']
    
    if 'fix' in config and not args.fix:
        args.fix = config['fix']
    
    if 'csv_output' in config:
        args.csv_output = config['csv_output']
    
    if 'native_geometry_filter' in config:
        args.native_geometry_filter = config['native_geometry_filter']


async def main():
    """Main entry point for the validation script."""
    parser = argparse.ArgumentParser(
        description="Validate USD files with concurrent processing and comprehensive reporting",
        epilog="Example: python validate.py input.usd output/ --kit_path kit.exe",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # Required arguments
    parser.add_argument("input_path", help="USD file or directory to validate")
    parser.add_argument("output_path", help="Output directory for validation logs and reports")
    
    # Kit configuration
    parser.add_argument("--kit_path", help=f"Path to Kit executable (default: {DEFAULT_KIT_PATH})")
    parser.add_argument("--validator_version", help="Asset validator version (e.g., 1.7.1)")
    parser.add_argument("--so_validator_version", help="Scene Optimizer validators version (e.g., 109.0.2)")
    parser.add_argument("--release_dir", help="Kit release directory (optional, will be derived from kit_path if not provided)")
    
    # Processing options
    parser.add_argument(
        "--input_glob",
        nargs="+",
        default=["*.usdc", "*.usda", "*.usd"],
        help="Glob patterns to match input files (default: *.usdc *.usda *.usd)"
    )
    parser.add_argument(
        "--recursive",
        action="store_true",
        help="Recursively search through subdirectories"
    )
    parser.add_argument(
        "--csv_output",
        action="store_true",
        default=True,
        help="Enable CSV output for validated files (default: enabled, use --no-csv-output to disable). "
             "In fine-grained mode, CSV is generated from aggregated rule results."
    )
    parser.add_argument(
        "--no-csv-output",
        dest="csv_output",
        action="store_false",
        help="Disable CSV output"
    )
    parser.add_argument(
        "--num_concurrent",
        type=int,
        default=10,
        help="Number of concurrent validation processes (default: 10)"
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_TIMEOUT,
        help=f"Timeout per file in seconds (default: {DEFAULT_TIMEOUT})"
    )
    parser.add_argument(
        "--skip_existing",
        action="store_true",
        help="Skip files that already have validation results"
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Apply fixes for validation errors (default: False)"
    )
    parser.add_argument(
        "--output-assets",
        type=str,
        help="Output path for fixed assets (only used with --fix, default: modifies in-place). "
             "Can be a directory (preserves filename) or specific file path for single file mode. "
             "Automatically converts USD format if file extension differs (e.g., .usdc to .usda)"
    )
    
    # Fine-grained mode options
    parser.add_argument(
        "--fine-grained",
        action="store_true",
        help="Run each validation rule as a separate process for accurate per-rule timing "
             "and better isolation. Slower but provides detailed performance diagnostics."
    )
    parser.add_argument(
        "--timeout-per-rule",
        type=int,
        default=600,
        help="Timeout per rule in seconds when using --fine-grained mode (default: 600)"
    )
    parser.add_argument(
        "--native-geometry-filter",
        action="store_true",
        default=True,
        help="Only run Omni:Geometry checks if native geometry is detected (default: True). "
             "Use --no-native-geometry-filter to always run geometry checks."
    )
    parser.add_argument(
        "--no-native-geometry-filter",
        dest="native_geometry_filter",
        action="store_false",
        help="Always run Omni:Geometry checks regardless of native geometry detection."
    )
    
    # Feature validation options
    feature_group = parser.add_argument_group('Feature Validation (mutually exclusive with fine-grained)')
    feature_group.add_argument(
        "--feature",
        help="Validate against a feature (e.g., minimal_placeable_visual). "
             "Uses the Asset Validator's feature registry. "
             "Mutually exclusive with --fine-grained mode."
    )
    feature_group.add_argument(
        "--feature-version",
        default="1.0.0",
        help="Feature version to validate against (default: 1.0.0)"
    )
    feature_group.add_argument(
        "--predicate",
        choices=['Any', 'IsError', 'IsWarning', 'IsFailure'],
        default='Any',
        help="Filter validation results by severity (default: Any). "
             "Only applies when using --feature."
    )
    
    # Report options
    parser.add_argument(
        "--report_format",
        choices=['text', 'csv'],
        default='text',
        help="Report output format (default: text)"
    )
    parser.add_argument(
        "--no_report",
        action="store_true",
        help="Skip report generation"
    )
    
    # Configuration file
    parser.add_argument(
        "--config",
        type=str,
        help="Path to YAML configuration file for validation settings"
    )

    args = parser.parse_args()
    
    # Load config if provided
    if args.config:
        try:
            config = load_validation_config(Path(args.config))
            apply_config_to_args(args, config)
        except Exception as e:
            print(f"Error loading config file: {e}")
            return 1
    
    # Auto-adjust incompatible options for feature mode
    if args.feature:
        # Fine-grained mode is not compatible with feature mode - silently disable it
        if args.fine_grained:
            print("Note: --fine-grained mode is not supported with --feature validation. Using standard feature mode.")
            args.fine_grained = False
        
        # Feature mode doesn't use native geometry filtering
        if not args.native_geometry_filter:
            print("Note: --feature mode doesn't use --no-native-geometry-filter (uses feature-defined rules).")
            args.native_geometry_filter = True  # Force it back to True

    # Set up paths (use provided or default)
    kit_path = args.kit_path if args.kit_path else DEFAULT_KIT_PATH
    if not setup_paths_from_config(kit_path, args.validator_version, args.so_validator_version, args.release_dir):
        return 1

    # Convert paths to Path objects
    input_path = Path(args.input_path)
    output_path = Path(args.output_path)

    # Validate input exists
    if not input_path.exists():
        print(f"Error: Input path does not exist: {input_path}")
        return 1

    print("=" * 80)
    print("USD ASSET VALIDATION")
    print("=" * 80)
    print(f"Kit path:         {KIT_PATH}")
    print(f"Validator:        {VALIDATOR_VERSION}")
    if SO_VALIDATOR_VERSION:
        print(f"SO Validators:    omni.scene.optimizer.validators-{SO_VALIDATOR_VERSION}")
    print("=" * 80)

    # Parse output_assets directory if provided
    output_assets_dir = Path(args.output_assets) if args.output_assets else None

    # Determine if input is a file or directory
    if input_path.is_file():
        # Single file validation mode
        mode_str = "FINE-GRAINED" if args.fine_grained else "STANDARD"
        print(f"SINGLE FILE VALIDATION MODE ({mode_str})")
        print("=" * 80)
        
        # Ensure output directory exists (create it if it's a directory path)
        if not output_path.suffix:  # No file extension, treat as directory
            output_path.mkdir(parents=True, exist_ok=True)
        else:  # Has extension, ensure parent directory exists
            output_path.parent.mkdir(parents=True, exist_ok=True)
        
        success = await validate_single_file(
            input_path,
            output_path,
            enable_csv_output=args.csv_output,
            timeout=args.timeout,
            fix=args.fix,
            output_assets_dir=output_assets_dir,
            fine_grained=args.fine_grained,
            num_concurrent=args.num_concurrent,
            timeout_per_rule=args.timeout_per_rule,
            native_geometry_filter=args.native_geometry_filter,
            feature=args.feature if hasattr(args, 'feature') else None,
            feature_version=args.feature_version if hasattr(args, 'feature_version') else "1.0.0",
            predicate=args.predicate if hasattr(args, 'predicate') else "Any"
        )
        
        # Generate report for single file if requested
        if not args.no_report and success:
            output_dir = output_path if output_path.is_dir() else output_path.parent
            await generate_validation_report(
                output_dir, 
                args.report_format,
                input_path=input_path,
                validator_version=VALIDATOR_VERSION,
                so_validator_version=SO_VALIDATOR_VERSION,
                kit_path=KIT_PATH,
                timeout=args.timeout,
                num_concurrent=args.num_concurrent,
                fix_enabled=args.fix,
                recursive=False,
                fine_grained=args.fine_grained,
                native_geometry_filter=args.native_geometry_filter,
                feature=args.feature if hasattr(args, 'feature') else None,
                feature_version=args.feature_version if hasattr(args, 'feature_version') else None,
                predicate=args.predicate if hasattr(args, 'predicate') else None
            )
        
        return 0 if success else 1
    
    elif input_path.is_dir():
        # Directory validation mode
        mode_str = "FINE-GRAINED" if args.fine_grained else "STANDARD"
        print(f"DIRECTORY VALIDATION MODE ({mode_str})")
        print("=" * 80)
        print(f"Input directory:  {input_path}")
        print(f"Output directory: {output_path}")
        if args.recursive:
            print("Recursive:        ENABLED")
        if args.fine_grained:
            print(f"Fine-grained:     ENABLED (per-rule timing)")
            print(f"Timeout/rule:     {args.timeout_per_rule}s")
        print("=" * 80)
        
        # Ensure output directory exists
        output_path.mkdir(parents=True, exist_ok=True)
        
        await validate_files_in_dir(
            input_path,
            output_path,
            input_glob=args.input_glob,
            recursive=args.recursive,
            enable_csv_output=args.csv_output,
            num_concurrent=args.num_concurrent,
            timeout=args.timeout,
            skip_existing=args.skip_existing,
            fix=args.fix,
            output_assets_dir=output_assets_dir,
            fine_grained=args.fine_grained,
            timeout_per_rule=args.timeout_per_rule,
            native_geometry_filter=args.native_geometry_filter,
            feature=args.feature if hasattr(args, 'feature') else None,
            feature_version=args.feature_version if hasattr(args, 'feature_version') else "1.0.0",
            predicate=args.predicate if hasattr(args, 'predicate') else "Any"
        )

        # Generate report
        if not args.no_report:
            await generate_validation_report(
                output_path, 
                args.report_format,
                input_path=input_path,
                validator_version=VALIDATOR_VERSION,
                so_validator_version=SO_VALIDATOR_VERSION,
                kit_path=KIT_PATH,
                timeout=args.timeout,
                num_concurrent=args.num_concurrent,
                fix_enabled=args.fix,
                recursive=args.recursive,
                fine_grained=args.fine_grained,
                native_geometry_filter=args.native_geometry_filter,
                feature=args.feature if hasattr(args, 'feature') else None,
                feature_version=args.feature_version if hasattr(args, 'feature_version') else None,
                predicate=args.predicate if hasattr(args, 'predicate') else None
            )

        return 0
    
    else:
        print(f"Error: Input path is neither a file nor a directory: {input_path}")
        return 1


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)

