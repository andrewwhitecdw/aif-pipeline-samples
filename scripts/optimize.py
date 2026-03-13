# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Concurrent USD Scene Optimizer

This script optimizes USD files using Scene Optimizer presets with concurrent processing,
following the same pattern as concurrent_conversion.py and validate.py for consistency.

Features:
- Concurrent optimization with configurable worker count
- Real-time progress tracking with visual progress bars
- Smart preset selection (file-specific or global fallback)
- Dynamic preset modification with native mesh path injection
- Flexible input/output modes (in-place or separate directories)
- Preserves directory structure when processing directories
- Generates detailed Kit log files (.kit.log) for each optimization
- Timeout handling for long-running optimizations
- Comprehensive statistics and error reporting
- Support for skeleton-bound mesh detection

Preset Selection Logic:
1. Check for file-specific JSON preset alongside USD file (e.g., model.usd -> model.json)
2. If not found, use the specified global preset file
3. Optionally inject native mesh paths dynamically into preset

Usage:
    python optimize.py <input_path> [output_path] --preset <preset.json> [options]

Arguments:
    input_path      USD file or directory to optimize
    output_path     Output file or directory (optional, defaults to in-place)

Options:
    --preset        Path to Scene Optimizer preset JSON file (required)
    --input_glob    Glob patterns to match input files (default: *.usdc *.usda *.usd)
    --kit_path      Path to Kit executable (required)
    --dynamic_preset Inject native mesh paths into preset dynamically
    --num_concurrent Number of concurrent processes (default: 4)
    --timeout       Timeout per file in seconds (default: 3600)
    --skip_existing Skip files where output already exists

Example:
    python optimize.py D:/input D:/output --preset preset.json --kit_path D:/kit/kit.exe --num_concurrent 4
"""

import asyncio
import argparse
import os
import json
import re
import shutil
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Tuple, Optional
from collections import defaultdict

import aiofiles
from tqdm import tqdm
from pxr import Usd, UsdGeom, UsdSkel


# ============================================================================
# SCENE OPTIMIZER HELPER FUNCTIONS
# ============================================================================

def is_mesh_bound_to_skeleton(mesh_prim) -> bool:
    """
    Check if a mesh prim is bound to a skeleton.
    
    Args:
        mesh_prim: The mesh prim to check
        
    Returns:
        bool: True if the mesh is bound to a skeleton, False otherwise
    """
    if not mesh_prim.IsA(UsdGeom.Mesh):
        return False
    
    # Check if the mesh has a SkelBindingAPI
    skel_binding_api = UsdSkel.BindingAPI(mesh_prim)
    if not skel_binding_api:
        return False
    
    # Check if the mesh has skeleton bindings
    skeleton = skel_binding_api.GetInheritedSkeleton()
    if skeleton:
        return True
    
    # Check for direct skeleton bindings
    skeleton_bindings = skel_binding_api.GetSkeletonBindings()
    if skeleton_bindings:
        return True
    
    # Check for animation source
    anim_source = skel_binding_api.GetAnimationSource()
    if anim_source:
        return True
    
    return False


def get_native_mesh_paths(stage_path: Path, avoid_bound_meshes: bool = True) -> List[str]:
    """
    Get all native mesh prim paths from the stage that are defined in the root layer.
    
    Args:
        stage_path: Path to the USD stage
        avoid_bound_meshes: Skip meshes bound to skeletons
        
    Returns:
        List of mesh prim paths
    """
    try:
        stage = Usd.Stage.Open(str(stage_path))
        if not stage:
            return []
        
        root_layer = stage.GetRootLayer()
        mesh_paths = []
        
        for prim in stage.Traverse():
            if prim.IsA(UsdGeom.Mesh):
                # Only include native meshes (not references, instances, payloads, or from sublayers)
                if not prim.IsInstance() and not prim.HasAuthoredReferences() and not prim.HasAuthoredPayloads():
                    # Check if the prim is defined in the root layer
                    prim_stack = prim.GetPrimStack()
                    if prim_stack and prim_stack[0].layer == root_layer:
                        # If we are avoiding bound meshes, skip if the mesh is bound to a skeleton
                        if avoid_bound_meshes and is_mesh_bound_to_skeleton(prim):
                            continue
                        mesh_paths.append(str(prim.GetPath()))
        
        return mesh_paths
    except Exception as e:
        print(f"\nWarning: Could not extract mesh paths from {stage_path}: {e}")
        return []


def generate_modified_preset(
    input_preset_path: Path,
    mesh_paths: List[str],
    output_preset_path: Optional[Path] = None
) -> Path:
    """
    Generate a modified preset JSON file with the given mesh paths.
    
    Only modifies operations that specifically work on mesh geometry.
    Material operations and other non-mesh operations are left unchanged.
    
    Args:
        input_preset_path: Path to the input preset JSON file
        mesh_paths: List of mesh prim paths to inject into the preset
        output_preset_path: Path to save the modified preset (creates temp file if None)
    
    Returns:
        Path to the generated preset file
    """
    # Operations that should receive dynamic mesh paths
    # These are geometry-specific operations that benefit from targeted mesh paths
    MESH_PATH_OPERATIONS = {
        'meshCleanup',
        'decimateMeshes', 
        'generateNormals',
        # 'deduplicateGeometry',
        # 'findCoincidingMeshes',
        'removeSmallGeometry',
        'computeExtents',
        'fitPrimitives',
        'mergeStaticMeshes',
        'simplifyMeshes'
    }
    
    # Read the input preset
    with open(input_preset_path, 'r') as f:
        preset_data = json.load(f)
    
    # Modify only mesh-specific operations
    for operation in preset_data:
        op_name = operation.get("operation", "")
        
        # Skip operations that don't work on mesh geometry
        if op_name not in MESH_PATH_OPERATIONS:
            continue
        
        # Update path fields for mesh operations
        if "paths" in operation:
            operation["paths"] = mesh_paths
        elif "meshPrimPaths" in operation:
            operation["meshPrimPaths"] = mesh_paths
        elif "primPaths" in operation:
            operation["primPaths"] = mesh_paths
        # Note: materialPrimPaths intentionally not modified here
    
    # Determine output path
    if output_preset_path is None:
        # Create a unique temporary file
        fd, temp_path = tempfile.mkstemp(suffix='.json', prefix='modified_preset_')
        os.close(fd)
        output_preset_path = Path(temp_path)
    else:
        # Ensure the output directory exists
        output_preset_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Write the modified preset
    with open(output_preset_path, 'w') as f:
        json.dump(preset_data, f, indent=4)
    
    return output_preset_path


def cleanup_artifacts_from_directory(directory: Path) -> Dict[str, int]:
    """
    Remove non-USD artifacts from a directory after copying.
    
    Removes:
    - Log files (*.log, *.kit.log)
    - Text files (*.txt)
    - CSV files (*.csv)
    - Scene Optimizer reports (*.so_report.txt)
    - Common validation/artifact subdirectories
    
    Args:
        directory: Directory to clean up
        
    Returns:
        Dictionary with counts of removed items by type
    """
    removed_counts = defaultdict(int)
    
    # File patterns to remove
    artifact_patterns = [
        "*.log",
        "*.kit.log", 
        "*.txt",
        "*.csv",
        "*.so_report.txt",
    ]
    
    # Subdirectory names to remove entirely (validation artifacts)
    artifact_subdirs = [
        "validation",
        "validation_results", 
        "logs",
        "_logs",
        "reports",
    ]
    
    # Remove artifact files
    for pattern in artifact_patterns:
        for file_path in directory.rglob(pattern):
            if file_path.is_file():
                try:
                    file_path.unlink()
                    removed_counts[pattern] += 1
                except Exception as e:
                    print(f"  Warning: Could not remove {file_path}: {e}")
    
    # Remove artifact subdirectories
    for subdir_name in artifact_subdirs:
        for subdir_path in directory.rglob(subdir_name):
            if subdir_path.is_dir():
                try:
                    shutil.rmtree(subdir_path)
                    removed_counts[f"dir:{subdir_name}"] += 1
                except Exception as e:
                    print(f"  Warning: Could not remove directory {subdir_path}: {e}")
    
    return dict(removed_counts)


def find_preset_for_file(
    input_file: Path,
    global_preset: Optional[Path]
) -> Optional[Path]:
    """
    Find the appropriate preset file for a given USD file.
    
    Checks for file-specific preset first, then falls back to global preset.
    
    Args:
        input_file: Path to the USD file
        global_preset: Path to the global fallback preset
        
    Returns:
        Path to the preset file, or None if not found
    """
    # Check for file-specific preset (same name, .json extension)
    file_specific_preset = input_file.with_suffix('.json')
    if file_specific_preset.exists():
        return file_specific_preset
    
    # Fall back to global preset
    if global_preset and global_preset.exists():
        return global_preset
    
    return None


# ============================================================================
# CONFIGURATION AND GLOBALS
# ============================================================================

# Default paths (can be overridden via command-line arguments)
DEFAULT_KIT_PATH = "D:/build/109.0/kit-app-template/_build/windows-x86_64/release/kit/kit.exe"

# Configuration - will be set from command line or config
KIT_PATH = None
DEFAULT_TIMEOUT = 3600  # 1 hour

# Global variables for progress tracking
progress_bar: Optional[tqdm] = None
progress_lock = asyncio.Lock()

# Statistics tracking
optimization_stats = {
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


# ============================================================================
# OPTIMIZATION PROCESSING
# ============================================================================

async def optimize_file(
    input_file: Path,
    output_file: Path,
    preset_file: Path,
    use_dynamic_preset: bool = False,
    timeout: int = DEFAULT_TIMEOUT
) -> Tuple[bool, Optional[str]]:
    """
    Optimize a single USD file asynchronously.
    
    Args:
        input_file: Path to the input USD file
        output_file: Path to the output USD file
        preset_file: Path to the Scene Optimizer preset JSON file
        use_dynamic_preset: Whether to inject native mesh paths into preset
        timeout: Timeout in seconds
        
    Returns:
        Tuple of (success, error_message)
    """
    global progress_bar
    
    # Ensure output directory exists
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Note: For non-destructive mode, the file has already been copied to output_file
    # by the caller (optimize_files). We always optimize in-place here.
    file_to_optimize = output_file
    
    # Prepare preset (possibly modified with dynamic mesh paths)
    preset_to_use = preset_file
    temp_preset = None
    mesh_paths = []
    
    if use_dynamic_preset:
        mesh_paths = get_native_mesh_paths(input_file)
        if mesh_paths:
            temp_preset = generate_modified_preset(preset_file, mesh_paths)
            preset_to_use = temp_preset
    
    # Get the helper script path (same directory as this script)
    helper_script = Path(__file__).parent / "optimize_single_file.py"
    if not helper_script.exists():
        return False, f"Helper script not found: {helper_script}"
    
    # Create log file path
    log_file_path = output_file.parent / f"{output_file.stem}.kit.log"
    
    # Build the Kit command using the helper script
    # Always optimize in-place since we've already copied to output location
    # Flags optimized for batch/headless processing based on NVIDIA best practices
    exec_value = f'"{helper_script}" --input "{file_to_optimize}" --output "{file_to_optimize}" --preset "{preset_to_use}"'
    command = [
        KIT_PATH,
        '--allow-root',                                # CI/container compatibility
        '--no-window',                                 # Headless mode
        '--enable', 'omni.scene.optimizer.core',
        '--enable', 'omni.usd',
        '--enable', 'omni.usd_resolver',               # Proper USD path resolution
        # Batch processing optimizations
        '--/app/fastShutdown=1',                       # Clean batch shutdown
        '--/app/file/ignoreUnsavedOnExit=true',        # Don't prompt for unsaved files
        '--/app/content/emptyStageOnStart=false',      # Don't create empty stage
        '--/crashreporter/gatherUserStory=0',          # Faster crash handling
        # Logging configuration
        f'--/log/file={log_file_path}',
        '--/log/fileLogLevel=verbose',
        '--/log/flushStandardStreamOutput=1',          # Flush output immediately
        # Execute optimization script (paths quoted to handle spaces)
        '--exec', exec_value,
    ]

    try:
        # Start the optimization process
        # Kit writes all logs (including our carb.log_* calls from --exec) to --/log/file
        # We discard stdout/stderr since all important output goes to the Kit log file
        process = await asyncio.create_subprocess_exec(
            *command,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL
        )
        
        # Wait for the process to complete
        try:
            await asyncio.wait_for(
                process.wait(),
                timeout=timeout
            )
        except asyncio.TimeoutError:
            process.kill()
            return False, "Timeout"
        finally:
            # Properly close subprocess transports to avoid "unclosed transport" warnings on Windows
            if hasattr(process, '_transport') and process._transport:
                process._transport.close()
        
        # Check result by reading the log file
        try:
            with open(log_file_path, 'r', encoding='utf-8', errors='ignore') as f:
                output = f.read()
        except:
            output = ""
        
        # Determine success (check for SUCCESS message in output)
        success = process.returncode == 0 and "SUCCESS: Optimization complete" in output
        
        # Append execution details to log file
        try:
            with open(log_file_path, 'a', encoding='utf-8') as f:
                f.write("\n" + "=" * 80 + "\n")
                f.write("OPTIMIZATION EXECUTION DETAILS\n")
                f.write("=" * 80 + "\n")
                f.write(f"Optimized file:           {output_file}\n")
                f.write(f"Timestamp:                {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Preset file:              {preset_to_use}\n")
                f.write(f"Dynamic preset:           {'Yes' if use_dynamic_preset else 'No'}\n")
                if use_dynamic_preset and mesh_paths:
                    f.write(f"Native meshes found:      {len(mesh_paths)}\n")
                f.write(f"Exit code:                {process.returncode}\n")
                f.write(f"Status:                   {'SUCCESS' if success else 'FAILED'}\n")
                f.write("\nCOMMAND EXECUTED:\n")
                f.write("-" * 80 + "\n")
                f.write(f"{command}\n")
                f.write("-" * 80 + "\n")
                
                # Read and append optimization summary if available
                summary_path = output_file.parent / f"{output_file.stem}.optimization_summary.txt"
                if summary_path.exists():
                    f.write("\n")
                    with open(summary_path, 'r') as sf:
                        f.write(sf.read())
                    # Clean up summary file
                    summary_path.unlink()
        except Exception as e:
            print(f"\nWarning: Could not append execution details to log file {log_file_path}: {e}")
        
        if success:
            return True, None
        else:
            error_msg = output if output else "Optimization failed"
            return False, error_msg
    
    finally:
        # Clean up temp preset file if created
        if temp_preset and temp_preset.exists():
            os.remove(temp_preset)


async def process_files(
    queue: asyncio.Queue,
    global_preset: Path,
    use_dynamic_preset: bool,
    pbar: tqdm,
    timeout: int,
    error_log: Path
) -> None:
    """
    Consumer: processes optimization files from the queue.
    
    Args:
        queue: Queue of (input_file, output_file) tuples to process
        global_preset: Global fallback preset file
        use_dynamic_preset: Whether to use dynamic preset modification
        pbar: Main progress bar
        timeout: Timeout in seconds per file
        error_log: Path to error log file
    """
    global progress_lock, optimization_stats
    
    while True:
        try:
            item = await queue.get()
            if item is None:  # Poison pill to stop consumer
                queue.task_done()
                break
            
            input_file, output_file = item
            
            try:
                # Find appropriate preset for this file
                preset_file = find_preset_for_file(Path(input_file), global_preset)
                
                if not preset_file:
                    error_msg = f"No preset file found for {input_file}"
                    print(f"\n{error_msg}")
                    optimization_stats['failed_files'] += 1
                    async with aiofiles.open(error_log, 'a') as f:
                        await f.write(f"{input_file}: {error_msg}\n")
                else:
                    success, error = await optimize_file(
                        Path(input_file),
                        Path(output_file),
                        preset_file,
                        use_dynamic_preset=use_dynamic_preset,
                        timeout=timeout
                    )
                    
                    if success:
                        optimization_stats['processed_files'] += 1
                    elif error == "Timeout":
                        optimization_stats['timed_out_files'] += 1
                        async with aiofiles.open(error_log.parent / "timed_out.log", 'a') as f:
                            await f.write(f"{input_file}\n")
                    else:
                        optimization_stats['failed_files'] += 1
                        async with aiofiles.open(error_log, 'a') as f:
                            await f.write(f"{input_file}: {error}\n")
                        
            except Exception as e:
                print(f"\nError processing {input_file}: {e}")
                optimization_stats['failed_files'] += 1
                async with aiofiles.open(error_log, 'a') as f:
                    await f.write(f"{input_file}: {str(e)}\n")
            finally:
                async with progress_lock:
                    pbar.update(1)
                queue.task_done()
                
        except Exception as e:
            print(f"\nConsumer error: {e}")


async def optimize_files(
    input_path: Path,
    output_path: Optional[Path],
    preset_file: Path,
    input_glob: List[str] = ["*.usdc", "*.usda", "*.usd"],
    use_dynamic_preset: bool = False,
    num_concurrent: int = 4,
    timeout: int = DEFAULT_TIMEOUT,
    skip_existing: bool = False
) -> None:
    """
    Optimize USD files using concurrent processing.
    
    Args:
        input_path: Input file or directory
        output_path: Output file or directory (None for in-place)
        preset_file: Scene Optimizer preset file
        input_glob: Glob patterns to match input files
        use_dynamic_preset: Whether to inject native mesh paths
        num_concurrent: Number of concurrent processes
        timeout: Timeout in seconds per file
        skip_existing: Skip files where output already exists
    """
    global progress_bar, optimization_stats
    
    # Reset progress tracking
    progress_bar = None
    optimization_stats['start_time'] = time.time()
    
    # Convert single pattern to list
    if isinstance(input_glob, str):
        input_glob = [input_glob]
    
    # Determine input files and output paths
    input_files = []
    output_files = []
    
    if input_path.is_file():
        # Single file mode
        if output_path:
            # Determine the actual output file path
            # If output_path has no suffix (no file extension), treat it as a directory
            if output_path.is_dir() or not output_path.suffix:
                # output_path is a directory (existing or intended)
                out_file = output_path / input_path.name
            else:
                # output_path is a specific file path
                out_file = output_path
            
            # Check if input and output resolve to the same file
            if out_file.resolve() != input_path.resolve():
                # Different paths - copy file to output location first
                out_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(input_path, out_file)
                print(f"Copied {input_path.name} to {out_file.parent}")
                print("  Note: If this file has relative references, they may not resolve correctly.")
                # Optimize the copy in-place
                input_files = [out_file]
                output_files = [out_file]
            else:
                # Same file - in-place optimization
                input_files = [input_path]
                output_files = [input_path]
        else:
            # No output specified - in-place optimization
            input_files = [input_path]
            output_files = [input_path]
    else:
        # Directory mode
        if output_path and output_path.resolve() != input_path.resolve():
            # Non-destructive mode: Copy entire directory tree first
            # This preserves all relative references between files
            print(f"\nCopying directory tree to preserve references...")
            print(f"  From: {input_path}")
            print(f"  To:   {output_path}")
            
            if output_path.exists():
                # Merge with existing - copy new/updated files
                shutil.copytree(input_path, output_path, dirs_exist_ok=True)
            else:
                shutil.copytree(input_path, output_path)
            
            print(f"  Done. All files copied, relative references preserved.")
            
            # Clean up non-USD artifacts from the copied directory
            print(f"  Cleaning up validation artifacts and logs...")
            cleanup_counts = cleanup_artifacts_from_directory(output_path)
            if cleanup_counts:
                total_removed = sum(cleanup_counts.values())
                print(f"  Removed {total_removed} artifact files/directories")
            else:
                print(f"  No artifacts to clean up")
            print()
            
            # Now find USD files in the OUTPUT directory and optimize them in-place
            all_output_files = []
            for pattern in input_glob:
                all_output_files.extend([f for f in output_path.rglob(pattern) if f.is_file()])
            
            for file_path in all_output_files:
                # Skip if already optimized and skip_existing is True
                # (Check for .kit.log file as indicator of previous optimization)
                log_file = file_path.parent / f"{file_path.stem}.kit.log"
                if skip_existing and log_file.exists():
                    optimization_stats['skipped_files'] += 1
                    continue
                
                # Optimize in-place (input = output since we're working on the copy)
                input_files.append(file_path)
                output_files.append(file_path)
        else:
            # In-place mode: optimize files directly in input directory
            all_input_files = []
            for pattern in input_glob:
                all_input_files.extend([f for f in input_path.rglob(pattern) if f.is_file()])
            
            for file_path in all_input_files:
                # Skip if already optimized and skip_existing is True
                log_file = file_path.parent / f"{file_path.stem}.kit.log"
                if skip_existing and log_file.exists():
                    optimization_stats['skipped_files'] += 1
                    continue
                
                input_files.append(file_path)
                output_files.append(file_path)
    
    total_files = len(input_files)
    optimization_stats['total_files'] = total_files + optimization_stats['skipped_files']
    
    if total_files == 0:
        print("No files to process")
        if optimization_stats['skipped_files'] > 0:
            print(f"Skipped {optimization_stats['skipped_files']} existing optimizations")
        return
    
    # Verify Kit path
    if not Path(KIT_PATH).exists():
        print(f"Kit path does not exist: {KIT_PATH}")
        return
    
    # Verify preset file
    if not preset_file.exists():
        print(f"Preset file does not exist: {preset_file}")
        return

    print(f"Found {total_files} files to optimize")
    if optimization_stats['skipped_files'] > 0:
        print(f"Skipping {optimization_stats['skipped_files']} existing optimizations")
    print(f"Using {num_concurrent} concurrent processes")
    print(f"Preset: {preset_file}")
    if use_dynamic_preset:
        print("Dynamic preset modification: ENABLED")
    print()
    
    # Create main progress bar
    progress_bar = tqdm(
        total=total_files,
        desc="Optimizing",
        leave=True,
        ncols=100,
        bar_format='{desc}: {percentage:3.0f}%|{bar:40}| {n_fmt}/{total_fmt} [{elapsed}<{remaining}]'
    )
    
    # Create error log path and ensure directory exists
    if output_path:
        # Determine if output_path is intended as a directory or file
        if input_path.is_dir():
            # Input is directory, output_path should be directory too
            error_log = output_path / "optimization_errors.log"
            output_path.mkdir(parents=True, exist_ok=True)
        else:
            # Input is file
            if output_path.is_dir() or not output_path.suffix:
                # output_path is a directory (or looks like one)
                error_log = output_path / "optimization_errors.log"
                output_path.mkdir(parents=True, exist_ok=True)
            else:
                # output_path is a file path, use its parent for log
                error_log = output_path.parent / "optimization_errors.log"
                output_path.parent.mkdir(parents=True, exist_ok=True)
    else:
        error_log = input_path.parent / "optimization_errors.log"
    
    # Create queue and consumer tasks
    queue = asyncio.Queue()
    consumers = [
        asyncio.create_task(
            process_files(queue, preset_file, use_dynamic_preset, progress_bar, timeout, error_log)
        )
        for _ in range(num_concurrent)
    ]
    
    # Add files to queue
    for input_file, output_file in zip(input_files, output_files):
        await queue.put((str(input_file), str(output_file)))
    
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
    
    optimization_stats['end_time'] = time.time()
    
    # Print summary statistics
    print_optimization_summary()


def print_optimization_summary() -> None:
    """Print optimization statistics summary."""
    print("\n" + "=" * 80)
    print("OPTIMIZATION SUMMARY")
    print("=" * 80)
    
    total = optimization_stats['total_files']
    processed = optimization_stats['processed_files']
    skipped = optimization_stats['skipped_files']
    failed = optimization_stats['failed_files']
    timed_out = optimization_stats['timed_out_files']
    
    print(f"Total files:           {total}")
    print(f"Successfully optimized: {processed}")
    print(f"Skipped (existing):    {skipped}")
    print(f"Failed:                {failed}")
    print(f"Timed out:             {timed_out}")
    
    if optimization_stats['start_time'] and optimization_stats['end_time']:
        elapsed = optimization_stats['end_time'] - optimization_stats['start_time']
        print(f"\nTotal time:            {elapsed:.2f} seconds")
        if processed > 0:
            avg_time = elapsed / processed
            print(f"Average per file:      {avg_time:.2f} seconds")
    
    print("=" * 80)


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

async def main():
    """Main entry point for the optimization script."""
    parser = argparse.ArgumentParser(
        description="Optimize USD files with concurrent processing using Scene Optimizer",
        epilog="Example: python optimize.py input/ output/ --preset preset.json --kit_path kit.exe --num_concurrent 4",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    # Required arguments
    parser.add_argument("input_path", help="Input USD file or directory")
    parser.add_argument("output_path", nargs='?', default=None, help="Output file or directory (optional, defaults to in-place)")
    
    # Kit and preset configuration
    parser.add_argument("--kit_path", help=f"Path to Kit executable (default: {DEFAULT_KIT_PATH})")
    parser.add_argument("--preset", required=True, help="Path to Scene Optimizer preset JSON file")
    
    # Processing options
    parser.add_argument(
        "--input_glob",
        nargs="+",
        default=["*.usdc", "*.usda", "*.usd"],
        help="Glob patterns to match input files (default: *.usdc *.usda *.usd)"
    )
    parser.add_argument(
        "--dynamic_preset",
        action="store_true",
        help="Inject native mesh paths into preset dynamically"
    )
    parser.add_argument(
        "--num_concurrent",
        type=int,
        default=4,
        help="Number of concurrent optimization processes (default: 4)"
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
        help="Skip files where output already exists"
    )

    args = parser.parse_args()

    # Set global Kit path (use provided or default)
    global KIT_PATH
    KIT_PATH = args.kit_path if args.kit_path else DEFAULT_KIT_PATH
    
    # Validate Kit path exists
    if not os.path.exists(KIT_PATH):
        print(f"Error: Kit executable not found at: {KIT_PATH}")
        print(f"Please specify correct path using --kit_path")
        return 1

    # Convert paths to Path objects
    input_path = Path(args.input_path)
    output_path = Path(args.output_path) if args.output_path else None
    preset_file = Path(args.preset)

    # Ensure input exists
    if not input_path.exists():
        print(f"Error: Input path does not exist: {input_path}")
        return 1

    print("=" * 80)
    print("USD SCENE OPTIMIZATION")
    print("=" * 80)
    print(f"Input path:       {input_path}")
    print(f"Output path:      {output_path if output_path else 'IN-PLACE'}")
    print(f"Preset file:      {preset_file}")
    print(f"Kit path:         {KIT_PATH}")
    print("=" * 80)

    # Run optimization
    await optimize_files(
        input_path,
        output_path,
        preset_file,
        input_glob=args.input_glob,
        use_dynamic_preset=args.dynamic_preset,
        num_concurrent=args.num_concurrent,
        timeout=args.timeout,
        skip_existing=args.skip_existing
    )

    return 0


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)

