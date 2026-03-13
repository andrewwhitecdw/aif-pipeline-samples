# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Validate Command - Wraps scripts/validate.py
"""

import subprocess
import sys
from pathlib import Path
from rich.console import Console

console = Console()


def get_script_path() -> Path:
    """Get path to validate.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "scripts" / "validate.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find validate.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def run_validate(input_dir, output_dir, stage, concurrent, skip_existing, fix, output_assets_dir, kit_path, config, fine_grained=False, no_native_geometry_filter=False, feature=None, feature_version=None, predicate=None):
    """Run asset validation
    
    Args:
        input_dir: Input directory with USD files OR single USD file
        output_dir: Output directory for validation results (logs)
        stage: Validation stage (pre/post)
        concurrent: Number of concurrent processes (overrides config if provided)
        skip_existing: Skip already validated files
        fix: Apply fixes for validation errors
        output_assets_dir: Output directory for fixed assets (if fix=True)
        kit_path: Path to Kit executable (optional, uses script default if not provided)
        config: Config object
        fine_grained: Run each validation rule as separate process (CLI flag overrides config)
        no_native_geometry_filter: If True, always run geometry checks regardless of native geometry
        feature: Feature name to validate against (e.g., "minimal_placeable_visual")
        feature_version: Version of the feature (default: "1.0.0")
        predicate: Severity filter for feature validation (default: "Any")
    """
    # Ensure output directory exists
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Check if input is a file or directory
    input_path = Path(input_dir)
    is_single_file = input_path.is_file()
    
    console.print(f"\n[bold cyan]Asset Validation ({stage}-metadata)[/bold cyan]")
    console.print(f"Input:  {input_dir}")
    console.print(f"Output: {output_dir}")
    console.print(f"Kit:    {kit_path}")
    
    # Build command - new validate.py runs standalone
    script = get_script_path()
    
    # Get config values (CLI flag overrides config)
    concurrent = concurrent or config.get('validation', {}).get('concurrent', 10)
    timeout = config.get('validation', {}).get('timeout', 3600)
    csv_output = config.get('validation', {}).get('csv_output', True)  # Default to True for CLI
    report_format = config.get('validation', {}).get('report_format', 'text')
    validator_version = config.get('validation', {}).get('validator_version')
    so_validator_version = config.get('validation', {}).get('so_validator_version')
    fine_grained = fine_grained or config.get('validation', {}).get('fine_grained', False)
    timeout_per_rule = config.get('validation', {}).get('timeout_per_rule', 600)
    # native_geometry_filter: True = only run geometry if native geo present (default)
    # False = always run geometry checks
    native_geometry_filter = config.get('validation', {}).get('native_geometry_filter', True)
    if no_native_geometry_filter:
        native_geometry_filter = False
    release_dir = config.get_kit_release_dir()
    
    # Feature mode from config (CLI args override)
    if not feature and config.get('validation', {}).get('mode') == 'feature':
        feature_config = config.get('validation', {}).get('feature', {})
        feature = feature or feature_config.get('name')
        feature_version = feature_version or feature_config.get('version', '1.0.0')
        predicate = predicate or feature_config.get('predicate', 'Any')
    
    # Auto-adjust incompatible options when using feature mode
    if feature:
        if fine_grained:
            console.print("[yellow]Note: Fine-grained mode is not compatible with feature validation. Disabling fine-grained mode.[/yellow]")
            fine_grained = False
        if not native_geometry_filter:
            console.print("[yellow]Note: Feature mode uses feature-defined rules (ignoring native geometry filter setting).[/yellow]")
            native_geometry_filter = True
    
    cmd = [
        sys.executable,
        str(script),
        str(input_dir),
        str(output_dir),
        "--num_concurrent", str(concurrent),
        "--timeout", str(timeout)
    ]
    
    # Add --recursive only for directories
    if not is_single_file:
        cmd.append("--recursive")
    
    # Add kit_path if provided
    if kit_path:
        cmd.extend(["--kit_path", str(kit_path)])
    
    if release_dir:
        cmd.extend(["--release_dir", str(release_dir)])
    
    if skip_existing:
        cmd.append("--skip_existing")
    
    if csv_output:
        cmd.append("--csv_output")
    
    if report_format:
        cmd.extend(["--report_format", report_format])
    
    if validator_version:
        cmd.extend(["--validator_version", validator_version])
    
    if so_validator_version:
        cmd.extend(["--so_validator_version", so_validator_version])
    
    if fix:
        cmd.append("--fix")
    
    if output_assets_dir:
        cmd.extend(["--output-assets", str(output_assets_dir)])
    
    if fine_grained:
        cmd.append("--fine-grained")
        cmd.extend(["--timeout-per-rule", str(timeout_per_rule)])
    
    if not native_geometry_filter:
        cmd.append("--no-native-geometry-filter")
    
    # Feature mode arguments
    if feature:
        cmd.extend(["--feature", feature])
        if feature_version:
            cmd.extend(["--feature-version", feature_version])
        if predicate:
            cmd.extend(["--predicate", predicate])
    
    console.print(f"[dim]Concurrent processes: {concurrent}[/dim]")
    if feature:
        console.print(f"[dim]Validation mode: FEATURE ({feature}@{feature_version or '1.0.0'})[/dim]")
        if predicate and predicate != 'Any':
            console.print(f"[dim]Severity filter: {predicate}[/dim]")
    if fine_grained:
        console.print(f"[dim]Fine-grained mode: ENABLED (per-rule timing)[/dim]")
        console.print(f"[dim]Timeout per rule: {timeout_per_rule}s[/dim]")
    if not native_geometry_filter and not feature:
        console.print(f"[dim]Native geometry filter: DISABLED (always run geometry checks)[/dim]")
    if fix:
        console.print(f"[dim]Fix mode: ENABLED (will apply fixes)[/dim]")
        if output_assets_dir:
            console.print(f"[dim]Fixed assets will be saved to: {output_assets_dir}[/dim]")
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    import time
    start_time = time.time()
    
    try:
        result = subprocess.run(cmd, check=True)
        elapsed_time = time.time() - start_time
        
        # Format elapsed time
        hours, remainder = divmod(int(elapsed_time), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            time_str = f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            time_str = f"{minutes}m {seconds}s"
        else:
            time_str = f"{seconds}s"
        
        console.print("\n[green][OK] Validation completed successfully[/green]")
        console.print(f"[green]Total time: {time_str}[/green]")
        console.print(f"Results saved to: {output_dir}")
        return result.returncode
    except subprocess.CalledProcessError as e:
        elapsed_time = time.time() - start_time
        hours, remainder = divmod(int(elapsed_time), 3600)
        minutes, seconds = divmod(remainder, 60)
        
        if hours > 0:
            time_str = f"{hours}h {minutes}m {seconds}s"
        elif minutes > 0:
            time_str = f"{minutes}m {seconds}s"
        else:
            time_str = f"{seconds}s"
        
        console.print(f"\n[red][FAIL] Validation failed with exit code {e.returncode}[/red]")
        console.print(f"[red]Total time: {time_str}[/red]")
        sys.exit(e.returncode)
    except KeyboardInterrupt:
        elapsed_time = time.time() - start_time
        console.print(f"\n[yellow]Validation interrupted by user after {int(elapsed_time)}s[/yellow]")
        sys.exit(1)

