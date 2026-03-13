#!/bin/bash
# Example usage of electrical metadata via aif-pipeline CLI

# Basic usage - property name derived from CSV Label field
aif-pipeline metadata electrical sample_electrical_data.csv output/phase1.usdc --prim Root

# Custom property name
aif-pipeline metadata electrical phase1_ac_current.csv output/phase1_current.usdc \
  --prim Root \
  --property Phase1_AC_Current

# Process multiple CSV files
aif-pipeline metadata electrical phase1_data.csv phase1.usdc --prim Root
aif-pipeline metadata electrical phase2_data.csv phase2.usdc --prim Root
aif-pipeline metadata electrical phase3_data.csv phase3.usdc --prim Root

# Check the generated USDC file
echo "Output file created with aif:electrical:* properties"
echo "Reference this in your main USD asset file"

