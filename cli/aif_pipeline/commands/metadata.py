# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Metadata Commands - Wraps create/apply_metadata.py
"""

import subprocess
import sys
from pathlib import Path
from rich.console import Console

console = Console()


def get_create_script_path() -> Path:
    """Get path to create_metadata_template.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "metadata" / "create_metadata_template.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find create_metadata_template.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def get_apply_script_path() -> Path:
    """Get path to apply_metadata.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "metadata" / "apply_metadata.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find apply_metadata.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def get_update_script_path() -> Path:
    """Get path to update_metadata.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "metadata" / "update_metadata.py"

    if not script_path.exists():
        console.print(f"[red]Error: Could not find update_metadata.py at {script_path}[/red]")
        sys.exit(1)

    return script_path


def get_electrical_script_path() -> Path:
    """Get path to electrical_metadata.py"""
    cli_dir = Path(__file__).parent.parent.parent
    script_path = cli_dir.parent / "metadata" / "electrical" / "electrical_metadata.py"
    
    if not script_path.exists():
        console.print(f"[red]Error: Could not find electrical_metadata.py at {script_path}[/red]")
        sys.exit(1)
    
    return script_path


def run_create_metadata(template_type, output):
    """Create metadata template
    
    Args:
        template_type: Type of template (core, electrical, thermal)
        output: Output JSON file path
    """
    console.print(f"\n[bold cyan]Creating Metadata Template[/bold cyan]")
    console.print(f"Type:   {template_type}")
    console.print(f"Output: {output}")
    
    # Build command
    script = get_create_script_path()
    cmd = [
        sys.executable,
        str(script),
        "--output", str(output),
        "--type", template_type
    ]
    
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        console.print(f"\n[green]OK Template created: {output}[/green]")
        console.print("Edit this file to customize your metadata properties.")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red]X Template creation failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)


def run_apply_metadata(input_json, output, default_prim, namespace=None):
    """Apply metadata to USD
    
    Args:
        input_json: Input metadata JSON file
        output: Output USD file
        default_prim: Default prim name
        namespace: Optional namespace override
    """
    console.print(f"\n[bold cyan]Applying Metadata[/bold cyan]")
    console.print(f"Input:  {input_json}")
    console.print(f"Output: {output}")
    console.print(f"Prim:   {default_prim}")
    
    # Build command
    script = get_apply_script_path()
    cmd = [
        sys.executable,
        str(script),
        "--input", str(input_json),
        "--output", str(output),
        "--default_prim", default_prim
    ]
    
    if namespace:
        cmd.extend(["--namespace", namespace])
    
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        console.print(f"\n[green]OK Metadata applied: {output}[/green]")
        console.print("Add this as a sublayer to your main asset.")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red]X Metadata application failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)


def run_update_metadata(usda_file, equipment_type=None, dry_run=False):
    """Update an existing USDA properties layer from the current template

    Args:
        usda_file: Path to the existing .usda file
        equipment_type: Equipment type (cdu, crah, ups, gb300_rack) or None for auto-detect
        dry_run: If True, only show what would change
    """
    console.print(f"\n[bold cyan]Updating Metadata Properties[/bold cyan]")
    console.print(f"File: {usda_file}")
    if equipment_type:
        console.print(f"Type: {equipment_type}")
    else:
        console.print("Type: [dim]auto-detect from aif:core:assetClass[/dim]")
    if dry_run:
        console.print("[yellow]Dry-run mode – no changes will be written[/yellow]")

    # Build command
    script = get_update_script_path()
    cmd = [
        sys.executable,
        str(script),
        str(usda_file),
    ]
    if equipment_type:
        cmd.extend(["--type", equipment_type])
    if dry_run:
        cmd.append("--dry-run")

    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")

    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        if not dry_run:
            console.print(f"\n[green]OK Metadata updated: {usda_file}[/green]")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red]X Metadata update failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)


def run_electrical_metadata(input_csv, output, default_prim, property_name=None):
    """Convert electrical CSV time-series data to USDC
    
    Args:
        input_csv: Input CSV file with electrical time-series data
        output: Output USDC file
        default_prim: Default prim name
        property_name: Optional custom property name
    """
    console.print(f"\n[bold cyan]Converting Electrical CSV to USDC[/bold cyan]")
    console.print(f"Input CSV:  {input_csv}")
    console.print(f"Output USDC: {output}")
    console.print(f"Prim:       {default_prim}")
    if property_name:
        console.print(f"Property:   {property_name}")
    
    # Build command
    script = get_electrical_script_path()
    cmd = [
        sys.executable,
        str(script),
        "--input", str(input_csv),
        "--output", str(output),
        "--default_prim", default_prim
    ]
    
    if property_name:
        cmd.extend(["--property_name", property_name])
    
    console.print(f"\n[dim]Running: {' '.join(cmd)}[/dim]\n")
    
    # Execute
    try:
        result = subprocess.run(cmd, check=True)
        console.print(f"\n[green]OK Electrical data converted: {output}[/green]")
        console.print("Binary USDC file created with Float2Array time-series data.")
        console.print("Reference this file in your main asset for electrical metadata.")
        return result.returncode
    except subprocess.CalledProcessError as e:
        console.print(f"\n[red]X Electrical conversion failed with exit code {e.returncode}[/red]")
        sys.exit(e.returncode)

