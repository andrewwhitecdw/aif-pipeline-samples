# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
AIF Pipeline CLI Setup

Unified command-line interface for CAD-to-USD asset processing workflows.
"""

from setuptools import setup, find_packages
from pathlib import Path

# Read README
readme_file = Path(__file__).parent / "README.md"
long_description = readme_file.read_text(encoding="utf-8") if readme_file.exists() else ""

# Read requirements
requirements_file = Path(__file__).parent / "requirements.txt"
requirements = []
if requirements_file.exists():
    with open(requirements_file, "r", encoding="utf-8") as f:
        requirements = [line.strip() for line in f if line.strip() and not line.startswith("#")]

setup(
    name="aif-pipeline",
    version="1.0.0",
    author="AIF Team",
    description="Unified CLI tool for CAD-to-USD asset processing pipeline",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/nvidia/aif-pipeline-samples",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 4 - Beta",
        "Intended Audience :: Developers",
        "Topic :: Multimedia :: Graphics :: 3D Modeling",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Operating System :: OS Independent",
    ],
    python_requires=">=3.10,<3.13",
    install_requires=requirements,
    entry_points={
        "console_scripts": [
            "aif-pipeline=aif_pipeline.cli:main",
        ],
    },
    include_package_data=True,
)

