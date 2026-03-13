# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
#!/usr/bin/env python3
"""
Generate configs for multiple Kit installations

This script demonstrates how to generate AIF Pipeline configs
for all your Kit installations in one go.

Edit the KIT_INSTALLATIONS list below with your actual paths.
"""

import sys
from pathlib import Path

# Import the config generation functions
from generate_config import generate_config, save_config

# Edit this list with your Kit installation paths.
# Use raw strings (r"...") on Windows or forward slashes on either platform.
KIT_INSTALLATIONS = [
    # Format: (kit_project_root, config_name)
    # Point at the Kit project root (the directory with repo.bat/repo.sh
    # or the NGC extract directory), NOT a _build/ subdirectory.
    #
    # Windows -- Kit App Template:
    # (r"D:\build\kit-app-template", "kat_109"),
    # Windows -- NGC manual install:
    # (r"D:\build\ngc\USD_Composer_109.0.3", "ngc_109"),
    #
    # Linux -- Kit App Template:
    # ("/home/user/kit-app-template", "kat_109"),
    # Linux -- NGC manual install:
    # ("/home/user/build/ngc/USD_Composer_109.0.3", "ngc_109"),
    #
    # Add your installations here...
]


def main():
    """Generate configs for all Kit installations"""
    
    print("=" * 70)
    print("Generating configs for multiple Kit installations")
    print("=" * 70)
    print(f"Output directory: ~/.aif-pipeline/\n")
    
    success_count = 0
    failed_count = 0
    failed_installs = []
    
    # Default output directory
    output_dir = Path.home() / ".aif-pipeline"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    for i, (install_dir, config_name) in enumerate(KIT_INSTALLATIONS, 1):
        print(f"\n[{i}/{len(KIT_INSTALLATIONS)}] Processing: {config_name}")
        print("-" * 70)
        
        install_path = Path(install_dir)
        
        # Check if installation exists
        if not install_path.exists():
            print(f"  [SKIP] Directory not found: {install_dir}")
            failed_count += 1
            failed_installs.append((config_name, "Directory not found"))
            continue
        
        try:
            # Generate config data using the shared function
            config_data = generate_config(install_path)
            
            # Save config using the shared function (uses Config class)
            output_path = output_dir / f"{config_name}_config.yaml"
            save_config(config_data, output_path)
            
            print(f"  [OK] Config generated: {config_name}_config.yaml")
            print(f"       Kit exe: {config_data.get('kit_exe', 'N/A')}")
            print(f"       CAD version: {config_data.get('cad_version', 'N/A')}")
            success_count += 1
            
        except Exception as e:
            print(f"  [ERROR] Failed to generate config: {e}")
            failed_count += 1
            failed_installs.append((config_name, str(e)))
    
    # Summary
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total installations: {len(KIT_INSTALLATIONS)}")
    print(f"Successfully generated: {success_count}")
    print(f"Failed: {failed_count}")
    
    if failed_installs:
        print("\nFailed installations:")
        for name, reason in failed_installs:
            print(f"  - {name}: {reason}")
    
    print(f"\nAll configs saved to: {output_dir}")
    print("\nNext steps:")
    print("  1. List configs: aif-pipeline config list")
    print("  2. Use a config: aif-pipeline config use <config_name>")
    print("  3. Show active config: aif-pipeline config show")
    
    return 0 if failed_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
