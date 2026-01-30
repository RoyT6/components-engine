#!/usr/bin/env python3
"""
ViewerDBX: Watch Time to Views Converter
Uses: Schema/ViewerDBX_WatchTime_to_Views_Config.json
GPU-accelerated with cuDF/RAPIDS
"""
import os
import sys
import json

# CRITICAL: Set environment BEFORE any CUDA imports
os.environ['LD_LIBRARY_PATH'] = '/usr/lib/wsl/lib:' + os.environ.get('LD_LIBRARY_PATH', '')
os.environ['NUMBA_CUDA_USE_NVIDIA_BINDING'] = '1'
os.environ['CUDA_VISIBLE_DEVICES'] = '0'
os.environ['CUDF_SPILL'] = 'on'

# Global state
GPU_ENABLED = False
cudf = None
cupy = None

def initialize_gpu():
    """Initialize GPU - CuPy MUST come before cuDF"""
    global cudf, cupy, GPU_ENABLED

    try:
        import cupy as cp
        cupy = cp
        _ = cp.cuda.Device(0).compute_capability

        import cudf as cf
        cudf = cf

        mem_free, mem_total = cp.cuda.runtime.memGetInfo()
        print(f"✓ GPU Ready: {mem_free/1e9:.1f}GB free / {mem_total/1e9:.1f}GB total")
        GPU_ENABLED = True
        return True

    except Exception as e:
        print(f"❌ GPU INIT FAILED: {e}")
        GPU_ENABLED = False
        return False

def clear_gpu_memory():
    """Free GPU memory"""
    if GPU_ENABLED:
        import gc
        gc.collect()
        cupy.get_default_memory_pool().free_all_blocks()
        cupy.get_default_pinned_memory_pool().free_all_blocks()

def load_config(config_path):
    """Load the watch time to views config"""
    with open(config_path, 'r') as f:
        return json.load(f)

def apply_watchtime_to_views(df, config, content_type='long_form'):
    """
    Apply watch time to views conversion based on config

    Parameters:
    -----------
    df : cudf.DataFrame
        Input dataframe with watch time columns
    config : dict
        Loaded config from ViewerDBX_WatchTime_to_Views_Config.json
    content_type : str
        'long_form' (default, 15 min/view) or 'short_form' (3 min/view)

    Returns:
    --------
    cudf.DataFrame with new estimated views columns
    """
    category = config['content_categories'][content_type]
    avg_duration = category['avg_view_duration_min']

    input_cols = config['column_mappings']['input_columns']
    output_cols = config['column_mappings']['output_columns']

    before_count = len(df)
    print(f"  Input rows: {before_count:,}")

    # Find the watch time column that exists in this dataframe
    total_min_col = None
    for col in input_cols['total_watch_time_min']:
        if col in df.columns:
            total_min_col = col
            break

    # If no minutes column, check for hours and convert
    if total_min_col is None:
        for col in input_cols['total_watch_time_hours']:
            if col in df.columns:
                print(f"  Converting {col} (hours) to minutes...")
                df['Total_Min'] = df[col] * 60.0
                total_min_col = 'Total_Min'
                break

    if total_min_col is None:
        raise ValueError(f"No watch time column found. Expected one of: {input_cols['total_watch_time_min']} or {input_cols['total_watch_time_hours']}")

    # Calculate Estimated Views
    df[output_cols['estimated_views']] = df[total_min_col] / avg_duration
    print(f"  ✓ Added {output_cols['estimated_views']} (divisor: {avg_duration} min/view)")

    # Calculate Estimated Views per Person per Day
    df[output_cols['estimated_views_per_person_per_day']] = df[total_min_col] / avg_duration
    print(f"  ✓ Added {output_cols['estimated_views_per_person_per_day']}")

    after_count = len(df)
    print(f"  Output rows: {after_count:,} (delta: {after_count - before_count})")

    return df

def main():
    """Main processing function"""
    # Paths (WSL format)
    base_path = '/mnt/c/Users/RoyT6/Downloads'
    config_path = f'{base_path}/Schema/ViewerDBX_WatchTime_to_Views_Config.json'

    # Load config
    print("Loading config...")
    config = load_config(config_path)
    print(f"  ✓ Config version: {config['metadata']['version']}")
    print(f"  ✓ Default category: {config['default_category']}")

    # Example usage - modify input/output paths as needed
    input_file = f'{base_path}/ViewerDBX_v50.00.parquet'
    output_file = f'{base_path}/ViewerDBX_v50.00_with_views.parquet'

    # Check if input exists
    if not os.path.exists(input_file):
        print(f"\n⚠ Input file not found: {input_file}")
        print("  Modify 'input_file' variable in main() to your parquet path")
        print("\n  Example usage:")
        print("    df = cudf.read_parquet('your_file.parquet')")
        print("    df = apply_watchtime_to_views(df, config, 'long_form')")
        print("    df.to_parquet('output.parquet')")
        return

    # Process
    print(f"\nReading: {input_file}")
    df = cudf.read_parquet(input_file)
    print(f"  ✓ Loaded {len(df):,} rows × {len(df.columns)} cols")

    print("\nApplying watch time to views conversion (long_form)...")
    df = apply_watchtime_to_views(df, config, content_type='long_form')

    print(f"\nSaving: {output_file}")
    df.to_parquet(output_file, compression='snappy', index=False)
    print(f"  ✓ Complete")

if __name__ == "__main__":
    if not initialize_gpu():
        sys.exit(1)
    try:
        main()
    finally:
        clear_gpu_memory()
