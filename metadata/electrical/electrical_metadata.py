# SPDX-FileCopyrightText: Copyright (c) 2024-2026 NVIDIA CORPORATION & AFFILIATES. All rights reserved.
# SPDX-License-Identifier: MIT
"""
Electrical Metadata CSV to USD
================================

Parses large CSV files containing electrical time-series data and creates 
a USDC (binary USD) file with Float2Array properties for efficient storage.

The CSV format expected:
- Header metadata (Model, Label, Waveform Type, etc.)
- Blank line separator
- Column headers (Labels, TIME, etc.)
- Data rows (time, value pairs)

Output creates aif:electrical:* namespaced properties in binary USDC format.

Usage:
    python electrical_metadata.py --input data.csv --output electrical.usdc --default_prim Root
    python electrical_metadata.py --input data.csv --output electrical.usdc --default_prim Root --property_name Phase1_Current
"""

import csv
import argparse
import os
import time
from pxr import Usd, Sdf, Vt, Gf
from typing import Dict, List, Tuple, Optional


def parse_csv_metadata(csv_path: str) -> Dict[str, str]:
    """
    Extract metadata from the CSV header section.
    
    Returns dictionary with metadata like Model, Label, Sample Interval, etc.
    """
    metadata = {}
    
    with open(csv_path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            
            # Stop at blank line (end of metadata section)
            if not line:
                break
                
            # Parse key,value pairs
            if ',' in line:
                parts = line.split(',', 1)
                if len(parts) == 2:
                    key = parts[0].strip()
                    value = parts[1].strip()
                    metadata[key] = value
    
    return metadata


def parse_csv_to_float2_array(csv_path: str, skip_rows: Optional[int] = None, show_progress: bool = True) -> Tuple[Vt.Vec2fArray, Dict[str, str], List[str]]:
    """
    Parse CSV file and extract time-series data as Float2Array.
    Optimized for large files (millions of rows).
    
    Args:
        csv_path: Path to the CSV file
        skip_rows: Number of header rows to skip (auto-detected if None)
        show_progress: Show progress for large files (default: True)
    
    Returns:
        Tuple of (Vec2fArray data, metadata dict, column headers)
    """
    print(f"Parsing CSV file: {csv_path}")
    
    # Get file size for progress reporting
    file_size_mb = os.path.getsize(csv_path) / (1024 * 1024)
    print(f"File size: {file_size_mb:.2f} MB")
    
    # First pass: extract metadata
    metadata = parse_csv_metadata(csv_path)
    
    # Print metadata info
    print("\nExtracted Metadata:")
    for key, value in metadata.items():
        print(f"  {key}: {value}")
    
    # Second pass: find data start and parse
    data_rows = []
    column_headers = []
    data_started = False
    blank_line_count = 0
    progress_interval = 100000  # Report every 100k rows
    
    print("\nParsing data rows...")
    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.reader(f)
        
        for row_num, row in enumerate(reader):
            # Skip empty rows until we find the column headers
            if not any(row):
                blank_line_count += 1
                continue
            
            # First non-empty row after blank line(s) is the column header
            if blank_line_count > 0 and not data_started:
                column_headers = [col.strip() for col in row]
                print(f"Column Headers: {column_headers}")
                data_started = True
                continue
            
            # Parse data rows
            if data_started:
                try:
                    # Assuming first two columns are the data pairs (TIME, VALUE)
                    if len(row) >= 2:
                        time_val = float(row[0])
                        data_val = float(row[1])
                        data_rows.append((time_val, data_val))
                        
                        # Progress reporting for large files
                        if show_progress and len(data_rows) % progress_interval == 0:
                            print(f"  Parsed {len(data_rows):,} rows...")
                except (ValueError, IndexError) as e:
                    # Skip rows that can't be parsed as floats
                    continue
    
    print(f"\n✓ Parsed {len(data_rows):,} data points")
    
    # Convert to USD Vec2fArray (Float2Array)
    print("Converting to USD Float2Array format...")
    start_convert = time.time()
    float2_array = Vt.Vec2fArray([Gf.Vec2f(time, value) for time, value in data_rows])
    convert_time = time.time() - start_convert
    print(f"✓ Conversion complete ({convert_time:.2f}s)")
    
    return float2_array, metadata, column_headers


def create_electrical_properties_layer(
    float2_data: Vt.Vec2fArray,
    metadata: Dict[str, str],
    output_path: str,
    default_prim_name: str,
    property_name: Optional[str] = None
) -> str:
    """
    Create USDC layer with electrical time-series data as Float2Array property.
    
    Args:
        float2_data: The Vec2fArray (Float2Array) containing time-value pairs
        metadata: Dictionary of metadata to store as custom attributes
        output_path: Path to output USDC file
        default_prim_name: Name of the default prim
        property_name: Optional custom property name (default: derived from metadata Label)
    
    Returns:
        Path to created USDC file
    """
    print(f"\nCreating USDC properties layer: {output_path}")
    
    # Ensure output has .usdc extension for binary format
    if not output_path.endswith('.usdc'):
        base = os.path.splitext(output_path)[0]
        output_path = f"{base}.usdc"
        print(f"  Adjusted output to binary format: {output_path}")
    
    # Create new USD layer (binary format determined by .usdc extension)
    layer = Sdf.Layer.CreateNew(output_path)
    if not layer:
        raise RuntimeError(f"Failed to create layer at: {output_path}")
    
    # Create stage from layer
    stage = Usd.Stage.Open(layer)
    
    # Create default prim
    default_prim_path = f"/{default_prim_name}"
    default_prim = stage.OverridePrim(default_prim_path)
    print(f"  Created default prim: {default_prim_path}")
    
    stage.SetDefaultPrim(default_prim)
    
    # Set edit target
    properties_layer = stage.GetRootLayer()
    stage.SetEditTarget(properties_layer)
    
    # Determine property name
    if property_name is None:
        # Derive from metadata Label if available
        label = metadata.get('Label', 'TimeSeries')
        property_name = label.replace(' ', '_').replace('-', '_')
    
    # Clean property name for USD
    clean_prop_name = property_name.replace('(', '').replace(')', '').replace('.', '_')
    
    # Create the Float2Array attribute with electrical namespace
    attr_name = f"aif:electrical:{clean_prop_name}"
    print(f"  Creating attribute: {attr_name}")
    
    attr = default_prim.CreateAttribute(attr_name, Sdf.ValueTypeNames.Float2Array)
    attr.Set(float2_data)
    
    # Add documentation
    label = metadata.get('Label', 'Electrical Time Series Data')
    units = metadata.get('Vertical Units', '')
    doc = f"{label} - Time series data"
    if units:
        doc += f" (Units: {units})"
    doc += " [AIF-MANAGED]"
    attr.SetDocumentation(doc)
    
    print(f"  Set {len(float2_data)} data points to {attr_name}")
    
    # Lock property in UI using customData
    custom_data = {
        'omni': {
            'kit': {
                'locked': True
            }
        }
    }
    attr.SetCustomData(custom_data)
    
    # Add metadata as additional string attributes
    print(f"  Adding {len(metadata)} metadata attributes...")
    for key, value in metadata.items():
        # Create metadata attribute name
        meta_attr_name = f"aif:electrical:meta_{key.replace(' ', '_')}"
        meta_attr = default_prim.CreateAttribute(meta_attr_name, Sdf.ValueTypeNames.String)
        meta_attr.Set(str(value))
        meta_attr.SetDocumentation(f"Metadata: {key} [AIF-MANAGED]")
        meta_attr.SetCustomData(custom_data)
    
    # Add layer metadata
    root_layer = stage.GetRootLayer()
    root_layer.customLayerData['template_type'] = 'electrical'
    root_layer.customLayerData['data_source'] = 'csv_timeseries'
    root_layer.customLayerData['record_count'] = len(float2_data)
    
    # Save the layer
    stage.Save()
    
    # Get file size
    file_size = os.path.getsize(output_path)
    size_mb = file_size / (1024 * 1024)
    
    print(f"  Saved USDC file: {output_path}")
    print(f"  File size: {size_mb:.2f} MB")
    print(f"  Data points: {len(float2_data)}")
    
    return output_path


def main():
    """Parse electrical CSV data and create USDC properties layer."""
    parser = argparse.ArgumentParser(
        description="Parse electrical CSV time-series data and create a USDC properties layer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python electrical_metadata.py --input data.csv --output electrical.usdc --default_prim Root
  python electrical_metadata.py --input phase1.csv --output phase1.usdc --default_prim Root --property_name Phase1_Current
        """
    )
    parser.add_argument(
        "--input",
        required=True,
        help="Input CSV file path"
    )
    parser.add_argument(
        "--output",
        required=True,
        help="Output .usdc properties layer file path"
    )
    parser.add_argument(
        "--default_prim",
        required=True,
        help="Name of the default prim to create (e.g., 'Root', 'Asset')"
    )
    parser.add_argument(
        "--property_name",
        required=False,
        help="Optional custom property name. If not specified, derives from CSV Label field."
    )
    
    args = parser.parse_args()
    
    print("=== Electrical CSV to USDC Converter ===")
    print(f"Input CSV: {args.input}")
    print(f"Output USDC: {args.output}")
    print(f"Default Prim: {args.default_prim}")
    if args.property_name:
        print(f"Property Name: {args.property_name}")
    
    # Validate input file exists
    if not os.path.exists(args.input):
        print(f"✗ Error: Input file does not exist: {args.input}")
        return 1
    
    # Parse CSV file
    print("\n" + "="*50)
    print("STEP 1: Parsing CSV File")
    print("="*50)
    parse_start = time.time()
    try:
        float2_data, metadata, column_headers = parse_csv_to_float2_array(args.input)
    except Exception as e:
        print(f"✗ Error parsing CSV file: {e}")
        import traceback
        traceback.print_exc()
        return 1
    parse_time = time.time() - parse_start
    
    if len(float2_data) == 0:
        print("✗ Error: No data points extracted from CSV")
        return 1
    
    print(f"✓ Successfully parsed CSV (took {parse_time:.2f}s)")
    
    # Create output directory if needed
    output_dir = os.path.dirname(args.output)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)
        print(f"Created output directory: {output_dir}")
    
    # Create properties layer
    print("\n" + "="*50)
    print("STEP 2: Creating USDC File")
    print("="*50)
    usd_start = time.time()
    try:
        output_file = create_electrical_properties_layer(
            float2_data,
            metadata,
            args.output,
            args.default_prim,
            args.property_name
        )
        usd_time = time.time() - usd_start
        total_time = parse_time + usd_time
        
        print(f"\n{'='*50}")
        print("✓ CONVERSION COMPLETE")
        print("="*50)
        print(f"Output file: {output_file}")
        print(f"Data points: {len(float2_data):,}")
        print(f"Parse time: {parse_time:.2f}s")
        print(f"USD creation time: {usd_time:.2f}s")
        print(f"Total time: {total_time:.2f}s")
        return 0
    except Exception as e:
        print(f"\n✗ Error creating USDC layer: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    exit(main())

