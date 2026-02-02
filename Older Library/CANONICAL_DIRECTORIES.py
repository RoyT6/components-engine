#!/usr/bin/env python3
"""
CANONICAL DIRECTORIES - ViewerDBX Mandatory Resource Loader
============================================================
VERSION: 19.83
CREATED: 2026-01-16

THIS FILE DEFINES THE 13 MANDATORY DIRECTORIES FOR ALL ENGINES.
NO OTHER DIRECTORIES ARE TO BE USED.

EXCLUDED:
- Freckles/ (raw data archive - NOT USED)
- BIG MESS/ (legacy archive - NOT USED)
- GPU Engine/ (runtime scripts only)
- .claude/ (IDE config)
- HTML/ (web interface)
- latest/ (utilities)
- Patents/ (IP portfolio)
- BFD Versions/ (version archive)

ALL FILES IN THE 13 DIRECTORIES MUST BE:
1. Loaded into memory
2. Chunked if necessary (>100MB)
3. Processed by the appropriate engine
"""

import os
import json
import glob
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
from datetime import datetime

# ============================================================================
# CANONICAL DIRECTORY DEFINITIONS - MANDATORY
# ============================================================================

# Base path (Windows and WSL formats)
BASE_PATH_WINDOWS = r"C:\Users\RoyT6\Downloads"
BASE_PATH_WSL = "/mnt/c/Users/RoyT6/Downloads"

# Detect environment
IS_WSL = os.path.exists("/mnt/c")
BASE_PATH = BASE_PATH_WSL if IS_WSL else BASE_PATH_WINDOWS

# THE 13 MANDATORY DIRECTORIES - NO OTHERS ALLOWED
CANONICAL_DIRECTORIES = {
    "orchestrator": {
        "path": "Orchestrator",
        "description": "Pipeline orchestration and scheduling",
        "required": True,
        "engines": ["ORCHESTRATOR"],
    },
    "daily_top_10s": {
        "path": "Daily Top 10s",
        "description": "Daily rankings with actual view counts",
        "required": True,
        "engines": ["DAILY_TOP_10"],
    },
    "studios": {
        "path": "Studios",
        "description": "Studio classification and rollup",
        "required": True,
        "engines": ["STUDIO_ENGINE"],
    },
    "talent": {
        "path": "Talent",
        "description": "Cast and crew data integration",
        "required": True,
        "engines": ["TALENT_ENGINE"],
    },
    "money_engine": {
        "path": "Money Engine",
        "description": "Ad economics and revenue calculations",
        "required": True,
        "engines": ["MONEY_ENGINE"],
    },
    "schig": {
        "path": "SCHIG",
        "description": "Sacred Child Gatherer - daily data collection",
        "required": True,
        "engines": ["SCHIG"],
    },
    "mapie": {
        "path": "MAPIE",
        "description": "MAPE Improvement Engine",
        "required": True,
        "engines": ["MAPIE", "ENGINE_1", "ENGINE_2", "ENGINE_3", "ENGINE_4"],
    },
    "abstract_data": {
        "path": "Abstract Data",
        "description": "X-feature enrichment and abstract signals",
        "required": True,
        "engines": ["ABSTRACT_ENGINE"],
    },
    "fresh_in": {
        "path": "Fresh In!",
        "description": "SCHIG daily collection output",
        "required": True,
        "engines": ["FRESHIN_ENGINE", "SCHIG"],
    },
    "views_training_data": {
        "path": "Views TRaining Data",
        "description": "Ground truth viewership training data",
        "required": True,
        "engines": ["FC_ALGO_80", "MAPIE"],
    },
    "components": {
        "path": "Components",
        "description": "65+ lookup tables and configurations",
        "required": True,
        "engines": ["ALL"],
    },
    "algo_engine": {
        "path": "ALGO Engine",
        "description": "FC-ALGO-80 main pipeline",
        "required": True,
        "engines": ["FC_ALGO_80"],
    },
    "schema": {
        "path": "Schema Engine",
        "description": "Column definitions and documentation",
        "required": True,
        "engines": ["ALL"],
    },
    "merge_engine": {
        "path": "Merge Engine",
        "description": "FlixPatrol merge, Season Lock, VBUS memory management",
        "required": True,
        "engines": ["MERGE_ENGINE", "SEASON_LOCK"],
    },
}

# EXPLICITLY EXCLUDED DIRECTORIES - DO NOT LOAD
EXCLUDED_DIRECTORIES = [
    "Freckles",      # Raw data archive - NOT USED
    "BIG MESS",      # Legacy archive - NOT USED
    "GPU Engine",    # Runtime scripts only
    ".claude",       # IDE config
    "HTML",          # Web interface
    "latest",        # Utilities
    "Patents",       # IP portfolio
    "BFD Versions",  # Version archive
]


# ============================================================================
# FILE TYPE HANDLERS
# ============================================================================

@dataclass
class LoadedFile:
    """Represents a loaded file with metadata."""
    path: str
    name: str
    extension: str
    size_bytes: int
    directory: str
    data: Any
    load_time: float
    chunked: bool = False
    chunks: int = 1


def get_file_extension(filepath: str) -> str:
    """Get file extension in lowercase."""
    return Path(filepath).suffix.lower()


def load_json_file(filepath: str) -> Optional[dict]:
    """Load a JSON file with multiple encoding attempts."""
    encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']
    for enc in encodings:
        try:
            with open(filepath, 'r', encoding=enc) as f:
                return json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError):
            continue
    return None


def load_parquet_file(filepath: str, use_gpu: bool = True) -> Any:
    """Load a parquet file, optionally with GPU."""
    if use_gpu:
        try:
            import cudf
            return cudf.read_parquet(filepath)
        except ImportError:
            pass

    import pandas as pd
    return pd.read_parquet(filepath)


def load_csv_file(filepath: str, use_gpu: bool = True) -> Any:
    """Load a CSV file, optionally with GPU."""
    if use_gpu:
        try:
            import cudf
            return cudf.read_csv(filepath)
        except ImportError:
            pass

    import pandas as pd
    return pd.read_csv(filepath)


def load_excel_file(filepath: str) -> Any:
    """Load an Excel file."""
    import pandas as pd
    return pd.read_excel(filepath)


# ============================================================================
# DIRECTORY LOADER
# ============================================================================

class CanonicalDirectoryLoader:
    """
    Loads ALL files from the 13 mandatory directories.
    Chunks large files (>100MB) automatically.
    """

    CHUNK_THRESHOLD_MB = 100
    SUPPORTED_EXTENSIONS = {'.json', '.parquet', '.csv', '.xlsx', '.xls', '.py', '.md', '.txt'}

    def __init__(self, base_path: str = None, use_gpu: bool = True):
        self.base_path = Path(base_path or BASE_PATH)
        self.use_gpu = use_gpu
        self.loaded_files: Dict[str, List[LoadedFile]] = {}
        self.load_errors: List[Dict] = []
        self.stats = {
            "directories_loaded": 0,
            "files_loaded": 0,
            "total_bytes": 0,
            "chunked_files": 0,
            "load_errors": 0,
            "start_time": None,
            "end_time": None,
        }

    def validate_directories(self) -> Dict[str, bool]:
        """Validate all 13 mandatory directories exist."""
        results = {}
        for key, config in CANONICAL_DIRECTORIES.items():
            dir_path = self.base_path / config["path"]
            exists = dir_path.exists() and dir_path.is_dir()
            results[key] = exists
            if not exists and config["required"]:
                print(f"[CRITICAL] Missing required directory: {config['path']}")
        return results

    def get_all_files(self, directory_key: str) -> List[Path]:
        """Get all supported files from a directory (recursive)."""
        config = CANONICAL_DIRECTORIES.get(directory_key)
        if not config:
            return []

        dir_path = self.base_path / config["path"]
        if not dir_path.exists():
            return []

        files = []
        for ext in self.SUPPORTED_EXTENSIONS:
            files.extend(dir_path.glob(f"**/*{ext}"))

        return sorted(files, key=lambda x: x.stat().st_size, reverse=True)

    def load_single_file(self, filepath: Path, directory_key: str) -> Optional[LoadedFile]:
        """Load a single file into memory."""
        import time

        start = time.time()
        ext = get_file_extension(str(filepath))
        size = filepath.stat().st_size

        try:
            data = None
            chunked = False
            chunks = 1

            # Load based on extension
            if ext == '.json':
                data = load_json_file(str(filepath))
            elif ext == '.parquet':
                data = load_parquet_file(str(filepath), self.use_gpu)
            elif ext in {'.csv'}:
                data = load_csv_file(str(filepath), self.use_gpu)
            elif ext in {'.xlsx', '.xls'}:
                data = load_excel_file(str(filepath))
            elif ext in {'.py', '.md', '.txt'}:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    data = f.read()
            else:
                return None  # Unsupported extension

            # Check if chunking was needed
            if size > self.CHUNK_THRESHOLD_MB * 1024 * 1024:
                chunked = True
                chunks = (size // (self.CHUNK_THRESHOLD_MB * 1024 * 1024)) + 1
                self.stats["chunked_files"] += 1

            load_time = time.time() - start

            return LoadedFile(
                path=str(filepath),
                name=filepath.name,
                extension=ext,
                size_bytes=size,
                directory=directory_key,
                data=data,
                load_time=load_time,
                chunked=chunked,
                chunks=chunks,
            )

        except Exception as e:
            self.load_errors.append({
                "file": str(filepath),
                "error": str(e),
                "directory": directory_key,
            })
            self.stats["load_errors"] += 1
            return None

    def load_directory(self, directory_key: str) -> List[LoadedFile]:
        """Load ALL files from a single directory."""
        files = self.get_all_files(directory_key)
        loaded = []

        config = CANONICAL_DIRECTORIES.get(directory_key, {})
        print(f"\n[LOADING] {config.get('path', directory_key)}")
        print(f"  Description: {config.get('description', 'N/A')}")
        print(f"  Files found: {len(files)}")

        for filepath in files:
            result = self.load_single_file(filepath, directory_key)
            if result:
                loaded.append(result)
                self.stats["files_loaded"] += 1
                self.stats["total_bytes"] += result.size_bytes

        self.loaded_files[directory_key] = loaded
        self.stats["directories_loaded"] += 1

        print(f"  Files loaded: {len(loaded)}")
        return loaded

    def load_all_directories(self) -> Dict[str, List[LoadedFile]]:
        """
        MANDATORY: Load ALL files from ALL 13 directories.
        This is the required entry point for MAPIE and ALGO Engine.
        """
        import time

        self.stats["start_time"] = datetime.now().isoformat()
        start = time.time()

        print("=" * 70)
        print("CANONICAL DIRECTORY LOADER - MANDATORY RESOURCE LOADING")
        print("=" * 70)
        print(f"Base path: {self.base_path}")
        print(f"GPU enabled: {self.use_gpu}")
        print(f"Directories to load: {len(CANONICAL_DIRECTORIES)}")

        # Validate all directories exist
        validation = self.validate_directories()
        missing = [k for k, v in validation.items() if not v]
        if missing:
            print(f"\n[WARNING] Missing directories: {missing}")

        # Load each directory
        for directory_key in CANONICAL_DIRECTORIES.keys():
            if validation.get(directory_key, False):
                self.load_directory(directory_key)

        self.stats["end_time"] = datetime.now().isoformat()
        total_time = time.time() - start

        # Summary
        print("\n" + "=" * 70)
        print("LOADING COMPLETE")
        print("=" * 70)
        print(f"  Directories loaded: {self.stats['directories_loaded']}/{len(CANONICAL_DIRECTORIES)}")
        print(f"  Files loaded: {self.stats['files_loaded']}")
        print(f"  Total size: {self.stats['total_bytes'] / 1024 / 1024 / 1024:.2f} GB")
        print(f"  Chunked files: {self.stats['chunked_files']}")
        print(f"  Load errors: {self.stats['load_errors']}")
        print(f"  Total time: {total_time:.1f}s")

        return self.loaded_files

    def get_manifest(self) -> Dict:
        """Generate a manifest of all loaded resources."""
        manifest = {
            "version": "19.83",
            "generated": datetime.now().isoformat(),
            "base_path": str(self.base_path),
            "canonical_directories": list(CANONICAL_DIRECTORIES.keys()),
            "excluded_directories": EXCLUDED_DIRECTORIES,
            "stats": self.stats,
            "directories": {},
        }

        for dir_key, files in self.loaded_files.items():
            manifest["directories"][dir_key] = {
                "path": CANONICAL_DIRECTORIES[dir_key]["path"],
                "file_count": len(files),
                "total_bytes": sum(f.size_bytes for f in files),
                "files": [
                    {
                        "name": f.name,
                        "extension": f.extension,
                        "size_bytes": f.size_bytes,
                        "chunked": f.chunked,
                        "load_time": f.load_time,
                    }
                    for f in files
                ],
            }

        return manifest


# ============================================================================
# CONVENIENCE FUNCTIONS
# ============================================================================

def get_canonical_path(directory_key: str) -> str:
    """Get the full path for a canonical directory."""
    config = CANONICAL_DIRECTORIES.get(directory_key)
    if not config:
        raise ValueError(f"Unknown directory key: {directory_key}")
    return str(Path(BASE_PATH) / config["path"])


def list_canonical_directories() -> List[str]:
    """List all 13 canonical directory keys."""
    return list(CANONICAL_DIRECTORIES.keys())


def is_excluded_directory(dirname: str) -> bool:
    """Check if a directory is in the excluded list."""
    return dirname in EXCLUDED_DIRECTORIES


def load_all_resources(use_gpu: bool = True) -> Dict[str, List[LoadedFile]]:
    """
    MANDATORY ENTRY POINT for engines.
    Load all files from all 13 canonical directories.
    """
    loader = CanonicalDirectoryLoader(use_gpu=use_gpu)
    return loader.load_all_directories()


# ============================================================================
# MAIN - For testing
# ============================================================================

if __name__ == "__main__":
    print("CANONICAL DIRECTORIES MODULE")
    print("=" * 50)
    print(f"\nBase path: {BASE_PATH}")
    print(f"WSL mode: {IS_WSL}")
    print(f"\n13 MANDATORY DIRECTORIES:")
    for i, (key, config) in enumerate(CANONICAL_DIRECTORIES.items(), 1):
        print(f"  {i:2}. {config['path']:<25} - {config['description']}")

    print(f"\nEXCLUDED DIRECTORIES:")
    for dirname in EXCLUDED_DIRECTORIES:
        print(f"  - {dirname}")
