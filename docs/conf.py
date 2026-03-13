# SPDX-FileCopyrightText: Copyright (c) 2025-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: Apache-2.0

"""Sphinx configuration for AIF Pipeline Samples documentation."""

import os
import sys

# -- Path setup ----------------------------------------------------------------
sys.path.insert(0, os.path.abspath("_extensions"))

# -- Project information -------------------------------------------------------
project = "AIF Pipeline Samples"
copyright = "2025-2026, NVIDIA Corporation"
author = "NVIDIA Corporation"
version = "1.0"
release = "1.0.0"

# -- General configuration -----------------------------------------------------
extensions = [
    "myst_parser",
    "sphinx.ext.autosectionlabel",
    "sphinx_copybutton",
    "sphinx_design",
]

# MyST Parser settings
myst_enable_extensions = [
    "colon_fence",
    "deflist",
    "fieldlist",
    "attrs_inline",
    "attrs_block",
    "tasklist",
    "substitution",
]

myst_heading_anchors = 3
myst_links_external_new_tab = True

# Autosection label settings
autosectionlabel_prefix_document = True

# Source settings
source_suffix = {
    ".md": "markdown",
    ".rst": "restructuredtext",
}
master_doc = "index"
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store", "README.md", ".venv", "cache"]

# -- HTML output ---------------------------------------------------------------
html_theme = "nvidia_sphinx_theme"
html_title = "AIF Pipeline Samples"
html_short_title = "AIF Pipeline Samples"

html_theme_options = {
    "collapse_navigation": False,
    "navigation_depth": 4,
    "show_toc_level": 2,
}

html_static_path = ["_static"]
html_css_files = ["custom.css"]
html_js_files = ["checklist.js"]

# -- Copy button configuration -------------------------------------------------
copybutton_prompt_text = r">>> |\.\.\. |\$ |In \[\d*\]: | {2,5}\.\.\.: | {5,8}: "
copybutton_prompt_is_regexp = True
