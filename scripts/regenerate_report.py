# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Regenerate Validation Report
=============================

Regenerates the validation_report.txt from existing validation logs.
Useful when the validation completed but report generation failed.
"""

import asyncio
import sys
from pathlib import Path

# Add scripts to path
sys.path.insert(0, str(Path(__file__).parent))

from validate import generate_validation_report

async def main():
    output_dir = Path('D:/vfi/bmw/BMW_Process_Simulate/Validation')
    
    print("=" * 80)
    print("REGENERATING VALIDATION REPORT")
    print("=" * 80)
    print(f"Output directory: {output_dir}")
    print()
    
    await generate_validation_report(
        output_dir=output_dir,
        fine_grained=True,
        validator_version=None,
        so_validator_version=None,
        kit_path=None,
        input_path=None,
        timeout=None,
        num_concurrent=None,
        fix_enabled=False,
        recursive=None
    )
    
    print()
    print("=" * 80)
    print("REPORT GENERATION COMPLETE")
    print("=" * 80)
    print(f"Check: {output_dir / 'validation_report.txt'}")

if __name__ == '__main__':
    asyncio.run(main())

