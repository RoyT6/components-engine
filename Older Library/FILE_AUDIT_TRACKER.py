#!/usr/bin/env python3
"""
FILE AUDIT TRACKER - ViewerDBX Complete File Audit System
==========================================================
VERSION: 19.83
CREATED: 2026-01-16

This module tracks ALL file loading and usage with columns:
  A: File name
  B: Rows
  C: Columns
  D: Confirm All Rows/Columns Loaded in Memory (with timing)
  E: Accessed by ALGO-80 Phase
  F: Confirm ML Training CUDA GPU (model used)
  G: Confirm 100% rows/columns used for training

EVERY FILE IN THE 13 MANDATORY DIRECTORIES MUST BE TRACKED.
"""

import os
import json
import time
from datetime import datetime
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Any
from pathlib import Path
from enum import Enum

# ============================================================================
# ENUMS FOR TRACKING
# ============================================================================

class LoadStatus(Enum):
    PENDING = "PENDING"
    LOADING = "LOADING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"

class GPUModel(Enum):
    NONE = "N/A"
    XGBOOST = "XGBoost-GPU"
    CATBOOST = "CatBoost-GPU"
    CUML_RF = "cuML-RF-GPU"
    ALL_THREE = "XGBoost+CatBoost+cuML"
    FEATURES_ONLY = "N/A (features)"
    CONFIG_ONLY = "N/A (config)"
    ALLOCATION = "N/A (allocation)"
    SIGNALS = "N/A (signals)"
    OUTPUT = "N/A (output)"

class UsageConfirmation(Enum):
    PENDING = "PENDING"
    PARTIAL = "PARTIAL"
    FULL_100 = "100% Use"
    FEATURES = "100% features"
    TRAINING = "100% training"
    TARGET = "100% target"
    GROUND_TRUTH = "100% ground truth"
    LOOKUP = "100% lookup"
    SIGNALS = "100% signals"
    ALLOCATION = "100% allocation"
    ALL_PHASES = "100% all phases"
    REGENERATED = "100% regenerated"

# ============================================================================
# FILE AUDIT RECORD
# ============================================================================

@dataclass
class FileAuditRecord:
    """
    Single file audit record with columns A-G.
    """
    # Column A: File name
    file_name: str
    file_path: str
    directory: str

    # Column B: Rows
    rows: int = 0

    # Column C: Columns
    columns: int = 0

    # Column D: Memory Load Confirmation
    load_status: str = "PENDING"
    load_time_seconds: float = 0.0
    load_timestamp: Optional[str] = None

    # Column E: ALGO-80 Phase Access
    phases_accessed: List[str] = field(default_factory=list)

    # Column F: GPU Model Used
    gpu_model: str = "N/A"
    gpu_confirmed: bool = False

    # Column G: Training Usage Confirmation
    usage_confirmation: str = "PENDING"
    rows_used: int = 0
    columns_used: int = 0
    usage_percentage: float = 0.0

    # Metadata
    file_type: str = ""
    file_size_bytes: int = 0

    def to_dict(self) -> dict:
        return asdict(self)

    def get_table_row(self) -> Dict[str, str]:
        """Return formatted row for display table."""
        load_display = f"Complete {self.load_time_seconds:.1f}s" if self.load_status == "COMPLETE" else self.load_status
        phases_display = ",".join(self.phases_accessed) if self.phases_accessed else "PENDING"

        return {
            "A_File": self.file_name,
            "B_Rows": f"{self.rows:,}" if self.rows > 0 else "-",
            "C_Columns": str(self.columns) if self.columns > 0 else "-",
            "D_Memory_Load": load_display,
            "E_ALGO80_Phase": phases_display,
            "F_GPU_Model": self.gpu_model,
            "G_Training_Use": self.usage_confirmation,
        }


# ============================================================================
# FILE AUDIT TRACKER
# ============================================================================

class FileAuditTracker:
    """
    Central tracker for all file audit records.
    Ensures every file in the 13 mandatory directories is tracked.
    """

    def __init__(self, run_id: str = None):
        self.run_id = run_id or f"RUN-{datetime.now().strftime('%Y%m%d-%H%M%S')}"
        self.start_time = datetime.now()
        self.records: Dict[str, FileAuditRecord] = {}
        self.summary = {
            "total_files": 0,
            "files_loaded": 0,
            "files_failed": 0,
            "total_rows": 0,
            "total_columns": 0,
            "gpu_confirmed_files": 0,
            "full_usage_confirmed": 0,
        }

    def register_file(self, file_path: str, directory: str, file_type: str = "") -> FileAuditRecord:
        """Register a file for tracking."""
        file_name = os.path.basename(file_path)
        record = FileAuditRecord(
            file_name=file_name,
            file_path=file_path,
            directory=directory,
            file_type=file_type or Path(file_path).suffix.lower(),
            file_size_bytes=os.path.getsize(file_path) if os.path.exists(file_path) else 0,
        )
        self.records[file_path] = record
        self.summary["total_files"] += 1
        return record

    def confirm_load(self, file_path: str, rows: int, columns: int, load_time: float):
        """
        Confirm Column D: All rows/columns loaded into memory.
        """
        if file_path not in self.records:
            raise ValueError(f"File not registered: {file_path}")

        record = self.records[file_path]
        record.rows = rows
        record.columns = columns
        record.load_time_seconds = load_time
        record.load_status = "COMPLETE"
        record.load_timestamp = datetime.now().isoformat()

        self.summary["files_loaded"] += 1
        self.summary["total_rows"] += rows
        self.summary["total_columns"] += columns

        print(f"[AUDIT D] {record.file_name}: {rows:,} rows x {columns} cols loaded in {load_time:.1f}s")

    def confirm_phase_access(self, file_path: str, phase: str):
        """
        Confirm Column E: Which ALGO-80 phase accessed the file.
        """
        if file_path not in self.records:
            raise ValueError(f"File not registered: {file_path}")

        record = self.records[file_path]
        if phase not in record.phases_accessed:
            record.phases_accessed.append(phase)

        print(f"[AUDIT E] {record.file_name}: Accessed by {phase}")

    def confirm_gpu_training(self, file_path: str, model: str):
        """
        Confirm Column F: ML training used CUDA GPU.
        Valid models: XGBoost-GPU, CatBoost-GPU, cuML-RF-GPU, XGBoost+CatBoost+cuML
        """
        if file_path not in self.records:
            raise ValueError(f"File not registered: {file_path}")

        record = self.records[file_path]
        record.gpu_model = model
        record.gpu_confirmed = "GPU" in model or model == "XGBoost+CatBoost+cuML"

        if record.gpu_confirmed:
            self.summary["gpu_confirmed_files"] += 1

        print(f"[AUDIT F] {record.file_name}: GPU Training = {model}")

    def confirm_usage(self, file_path: str, usage_type: str, rows_used: int = 0, columns_used: int = 0):
        """
        Confirm Column G: 100% of rows/columns used for training.
        Valid usage types: 100% Use, 100% features, 100% training, 100% target,
                          100% ground truth, 100% lookup, 100% signals, etc.
        """
        if file_path not in self.records:
            raise ValueError(f"File not registered: {file_path}")

        record = self.records[file_path]
        record.usage_confirmation = usage_type
        record.rows_used = rows_used or record.rows
        record.columns_used = columns_used or record.columns

        if record.rows > 0:
            record.usage_percentage = (record.rows_used / record.rows) * 100

        if "100%" in usage_type:
            self.summary["full_usage_confirmed"] += 1

        print(f"[AUDIT G] {record.file_name}: Usage = {usage_type}")

    def mark_failed(self, file_path: str, error: str):
        """Mark a file as failed to load."""
        if file_path not in self.records:
            return

        record = self.records[file_path]
        record.load_status = f"FAILED: {error}"
        self.summary["files_failed"] += 1

    def get_directory_summary(self, directory: str) -> List[Dict]:
        """Get all records for a specific directory as table rows."""
        rows = []
        for path, record in self.records.items():
            if record.directory == directory:
                rows.append(record.get_table_row())
        return rows

    def get_full_report(self) -> Dict:
        """Generate complete audit report."""
        return {
            "run_id": self.run_id,
            "start_time": self.start_time.isoformat(),
            "end_time": datetime.now().isoformat(),
            "summary": self.summary,
            "records": {path: record.to_dict() for path, record in self.records.items()},
        }

    def save_report(self, output_path: str):
        """Save audit report to JSON file."""
        report = self.get_full_report()
        with open(output_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        print(f"[AUDIT] Report saved to: {output_path}")

    def print_summary_table(self):
        """Print summary table of all files."""
        print("\n" + "=" * 120)
        print("FILE AUDIT SUMMARY")
        print("=" * 120)
        print(f"{'A: File':<45} {'B: Rows':>12} {'C: Cols':>8} {'D: Load':>15} {'E: Phase':>15} {'F: GPU':>20} {'G: Use':>15}")
        print("-" * 120)

        for path, record in sorted(self.records.items(), key=lambda x: x[1].directory):
            row = record.get_table_row()
            print(f"{row['A_File']:<45} {row['B_Rows']:>12} {row['C_Columns']:>8} {row['D_Memory_Load']:>15} {row['E_ALGO80_Phase']:>15} {row['F_GPU_Model']:>20} {row['G_Training_Use']:>15}")

        print("-" * 120)
        print(f"TOTALS: {self.summary['total_files']} files | {self.summary['files_loaded']} loaded | {self.summary['total_rows']:,} rows | GPU confirmed: {self.summary['gpu_confirmed_files']} | 100% use: {self.summary['full_usage_confirmed']}")
        print("=" * 120)


# ============================================================================
# GLOBAL TRACKER INSTANCE
# ============================================================================

# Global instance for use across all engines
AUDIT_TRACKER: Optional[FileAuditTracker] = None

def init_audit_tracker(run_id: str = None) -> FileAuditTracker:
    """Initialize the global audit tracker."""
    global AUDIT_TRACKER
    AUDIT_TRACKER = FileAuditTracker(run_id)
    return AUDIT_TRACKER

def get_audit_tracker() -> FileAuditTracker:
    """Get the global audit tracker, initializing if needed."""
    global AUDIT_TRACKER
    if AUDIT_TRACKER is None:
        AUDIT_TRACKER = FileAuditTracker()
    return AUDIT_TRACKER


# ============================================================================
# CONVENIENCE DECORATORS
# ============================================================================

def audit_file_load(directory: str, file_type: str = ""):
    """
    Decorator to automatically audit file loading.
    Usage:
        @audit_file_load("components", "parquet")
        def load_training_matrix(path):
            df = cudf.read_parquet(path)
            return df
    """
    def decorator(func):
        def wrapper(file_path, *args, **kwargs):
            tracker = get_audit_tracker()

            # Register file
            tracker.register_file(file_path, directory, file_type)

            # Time the load
            start = time.time()
            try:
                result = func(file_path, *args, **kwargs)
                load_time = time.time() - start

                # Get row/column counts
                rows = len(result) if hasattr(result, '__len__') else 0
                cols = len(result.columns) if hasattr(result, 'columns') else 0

                # Confirm load
                tracker.confirm_load(file_path, rows, cols, load_time)

                return result

            except Exception as e:
                tracker.mark_failed(file_path, str(e))
                raise

        return wrapper
    return decorator


# ============================================================================
# MAIN - For testing
# ============================================================================

if __name__ == "__main__":
    print("FILE AUDIT TRACKER MODULE")
    print("=" * 50)

    # Demo usage
    tracker = init_audit_tracker("TEST-RUN-001")

    # Register some test files
    tracker.register_file("/test/file1.parquet", "components", "parquet")
    tracker.confirm_load("/test/file1.parquet", 100000, 50, 2.5)
    tracker.confirm_phase_access("/test/file1.parquet", "Phase 2")
    tracker.confirm_phase_access("/test/file1.parquet", "Phase 4")
    tracker.confirm_gpu_training("/test/file1.parquet", "XGBoost+CatBoost+cuML")
    tracker.confirm_usage("/test/file1.parquet", "100% training", 100000, 50)

    tracker.register_file("/test/file2.json", "components", "json")
    tracker.confirm_load("/test/file2.json", 25, 0, 0.1)
    tracker.confirm_phase_access("/test/file2.json", "Phase 1")
    tracker.confirm_gpu_training("/test/file2.json", "N/A (config)")
    tracker.confirm_usage("/test/file2.json", "100% lookup", 25, 0)

    tracker.print_summary_table()
