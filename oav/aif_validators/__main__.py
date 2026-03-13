# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
from . import *  # noqa: F401, F403
from omni.asset_validator._cli import cli_main

# Create an alias for the entry point
main = cli_main

if __name__ == "__main__":
    cli_main()
