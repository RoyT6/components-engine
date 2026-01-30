#!/usr/bin/env python3
"""
╔══════════════════════════════════════════════════════════════════════════════╗
║                    MONEY ENGINE INTEROPERABILITY LAYER                       ║
║              Handshakes and Integration with ViewerDBX Engines               ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Provides standardized interfaces for:                                       ║
║    - FC-ALGO-80 (ML prediction pipeline)                                     ║
║    - Star Schema (platform allocation)                                       ║
║    - Studio Engine (revenue calculations)                                    ║
║    - SCHIG (daily data collection)                                           ║
║    - Abstract Engine (X-feature enrichment)                                  ║
╚══════════════════════════════════════════════════════════════════════════════╝

USAGE:
    from money_engine_interop import MoneyEngineInterop

    interop = MoneyEngineInterop()

    # Get platform config for FC-ALGO-80
    config = interop.get_platform_config()

    # Get CPM for Star Schema allocation
    cpm = interop.get_platform_cpm("netflix")

    # Validate handshake with Studio Engine
    status = interop.handshake_studio_engine()
"""

import os
import sys
import json
import platform
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, asdict

# =============================================================================
# PATH CONFIGURATION
# =============================================================================

# Detect WSL vs Windows
if 'microsoft' in platform.uname().release.lower() or 'wsl' in platform.uname().release.lower():
    BASE_PATH = Path("/mnt/c/Users/RoyT6/Downloads")
else:
    BASE_PATH = Path(r"C:\Users\RoyT6\Downloads")

# Engine directories
MONEY_ENGINE_DIR = BASE_PATH / "Money Engine"
STUDIO_ENGINE_DIR = BASE_PATH / "Studios"
ABSTRACT_ENGINE_DIR = BASE_PATH / "Abstract Data"
FRESH_IN_DIR = BASE_PATH / "Fresh In!"
MAPIE_DIR = BASE_PATH / "MAPIE"
DAILY_TOP10_DIR = BASE_PATH / "Daily Top 10s"
COMPONENTS_DIR = BASE_PATH / "Components"

# Money Engine files
PLATFORM_CONFIG_FILE = MONEY_ENGINE_DIR / "platform_config_live.json"
TRAINING_DATA_FILE = MONEY_ENGINE_DIR / "platform_training_data.parquet"
CPM_CACHE_FILE = MONEY_ENGINE_DIR / "cpm_benchmark_cache.json"
REFRESH_LOG_FILE = MONEY_ENGINE_DIR / "data_refresh_log.json"
AUDIT_LOG_FILE = MONEY_ENGINE_DIR / "money_engine_audit.log"

# BFD and Star Schema - auto-detect latest version
def _find_latest_file(pattern: str) -> Optional[Path]:
    """Find the latest version of a file matching pattern"""
    import glob
    matches = list(BASE_PATH.glob(pattern))
    if matches:
        # Sort by version number (extract from filename)
        return sorted(matches, key=lambda x: x.name)[-1]
    return None

BFD_FILE = _find_latest_file("BFD_V*.parquet") or BASE_PATH / "BFD_V27.54.parquet"
STAR_SCHEMA_FILE = _find_latest_file("BFD_Star_Schema_V*.parquet") or BASE_PATH / "BFD_Star_Schema_V27.54.parquet"


# =============================================================================
# DATA CLASSES
# =============================================================================

@dataclass
class HandshakeResult:
    """Result of an engine handshake"""
    engine_name: str
    status: str  # OK, WARN, FAIL
    timestamp: str
    files_found: List[str]
    files_missing: List[str]
    message: str


@dataclass
class PlatformEconomics:
    """Platform economics data for external consumption"""
    platform_id: str
    name: str
    global_subs_m: float
    ad_tier_pct: float
    avg_cpm_usd: float
    base_sub_price: float
    ad_sub_price: float
    churn_rate: float
    content_investment_b: float
    confidence: str
    last_updated: str


# =============================================================================
# INTEROPERABILITY CLASS
# =============================================================================

class MoneyEngineInterop:
    """
    Money Engine Interoperability Layer

    Provides standardized interfaces for all ViewerDBX engines to access
    platform economics and CPM data.
    """

    VERSION = "2.0"

    def __init__(self, auto_load: bool = True):
        """Initialize interop layer

        Args:
            auto_load: If True, automatically load platform config on init
        """
        self.platform_config: Dict[str, Any] = {}
        self.cpm_cache: Dict[str, Any] = {}
        self.last_refresh: Optional[str] = None
        self.audit_log: List[Dict] = []

        if auto_load:
            self.load_platform_config()
            self.load_cpm_cache()

    # =========================================================================
    # DATA LOADING
    # =========================================================================

    def load_platform_config(self) -> bool:
        """Load platform configuration from JSON file"""
        try:
            if PLATFORM_CONFIG_FILE.exists():
                with open(PLATFORM_CONFIG_FILE) as f:
                    self.platform_config = json.load(f)
                self._log_audit("LOAD", "platform_config", "OK",
                               f"Loaded {len(self.platform_config)} platforms")
                return True
            else:
                self._log_audit("LOAD", "platform_config", "FAIL",
                               "Config file not found")
                return False
        except Exception as e:
            self._log_audit("LOAD", "platform_config", "FAIL", str(e))
            return False

    def load_cpm_cache(self) -> bool:
        """Load CPM benchmark cache"""
        try:
            if CPM_CACHE_FILE.exists():
                with open(CPM_CACHE_FILE) as f:
                    self.cpm_cache = json.load(f)
                return True
        except Exception:
            pass
        return False

    # =========================================================================
    # PLATFORM DATA ACCESS
    # =========================================================================

    def get_platform_config(self) -> Dict[str, Any]:
        """Get full platform configuration

        Returns:
            Dict with all platform economics data
        """
        return self.platform_config.copy()

    def get_platform_economics(self, platform_id: str) -> Optional[PlatformEconomics]:
        """Get economics data for a specific platform

        Args:
            platform_id: Platform identifier (netflix, prime, disney, etc.)

        Returns:
            PlatformEconomics dataclass or None if not found
        """
        if platform_id not in self.platform_config:
            self._log_audit("GET", f"platform:{platform_id}", "WARN",
                           "Platform not found")
            return None

        p = self.platform_config[platform_id]
        meta = p.get("_metadata", {})

        return PlatformEconomics(
            platform_id=platform_id,
            name=p.get("name", ""),
            global_subs_m=p.get("global_subs_m", 0),
            ad_tier_pct=p.get("ad_tier_pct", 0),
            avg_cpm_usd=p.get("avg_cpm_usd", 0),
            base_sub_price=p.get("base_sub_price", 0),
            ad_sub_price=p.get("ad_sub_price", 0),
            churn_rate=p.get("churn_rate", 0),
            content_investment_b=p.get("content_investment_b", 0),
            confidence=meta.get("confidence", "low"),
            last_updated=meta.get("updated", "")
        )

    def get_platform_cpm(self, platform_id: str) -> float:
        """Get CPM rate for a platform

        Args:
            platform_id: Platform identifier

        Returns:
            CPM rate in USD, or 25.0 as default
        """
        if platform_id in self.platform_config:
            return self.platform_config[platform_id].get("avg_cpm_usd", 25.0)
        return 25.0  # Default fallback

    def get_all_cpms(self) -> Dict[str, float]:
        """Get CPM rates for all platforms

        Returns:
            Dict mapping platform_id to CPM
        """
        return {
            pid: p.get("avg_cpm_usd", 25.0)
            for pid, p in self.platform_config.items()
        }

    def get_subscriber_weights(self) -> Dict[str, float]:
        """Calculate platform weights based on subscriber counts

        Returns:
            Dict mapping platform_id to weight (0.0-1.0)
        """
        total_subs = sum(
            p.get("global_subs_m", 0)
            for p in self.platform_config.values()
        )

        if total_subs == 0:
            return {}

        return {
            pid: p.get("global_subs_m", 0) / total_subs
            for pid, p in self.platform_config.items()
        }

    # =========================================================================
    # ENGINE HANDSHAKES
    # =========================================================================

    def handshake_fc_algo_80(self) -> HandshakeResult:
        """Handshake with FC-ALGO-80 ML pipeline

        Verifies:
        - platform_training_data.parquet exists and readable
        - platform_config_live.json has required fields
        - BFD file exists
        """
        files_found = []
        files_missing = []

        # Check training data
        if TRAINING_DATA_FILE.exists():
            files_found.append(str(TRAINING_DATA_FILE))
        else:
            files_missing.append(str(TRAINING_DATA_FILE))

        # Check config
        if PLATFORM_CONFIG_FILE.exists():
            files_found.append(str(PLATFORM_CONFIG_FILE))
        else:
            files_missing.append(str(PLATFORM_CONFIG_FILE))

        # Check BFD
        if BFD_FILE.exists():
            files_found.append(str(BFD_FILE))
        else:
            files_missing.append(str(BFD_FILE))

        # Verify config has required fields
        required_fields = ["ad_tier_pct", "avg_cpm_usd", "global_subs_m"]
        config_valid = all(
            all(f in p for f in required_fields)
            for p in self.platform_config.values()
        )

        if files_missing:
            status = "FAIL"
            message = f"Missing files: {', '.join(files_missing)}"
        elif not config_valid:
            status = "WARN"
            message = "Config missing required fields"
        else:
            status = "OK"
            message = f"Ready for FC-ALGO-80. {len(self.platform_config)} platforms loaded."

        result = HandshakeResult(
            engine_name="FC-ALGO-80",
            status=status,
            timestamp=datetime.now().isoformat(),
            files_found=files_found,
            files_missing=files_missing,
            message=message
        )

        self._log_audit("HANDSHAKE", "FC-ALGO-80", status, message)
        return result

    def handshake_star_schema(self) -> HandshakeResult:
        """Handshake with Star Schema allocation engine

        Verifies:
        - Platform weights can be calculated
        - Star schema file exists
        """
        files_found = []
        files_missing = []

        if STAR_SCHEMA_FILE.exists():
            files_found.append(str(STAR_SCHEMA_FILE))
        else:
            files_missing.append(str(STAR_SCHEMA_FILE))

        # Verify weights can be calculated
        weights = self.get_subscriber_weights()

        if files_missing:
            status = "FAIL"
            message = f"Missing: {STAR_SCHEMA_FILE}"
        elif not weights:
            status = "WARN"
            message = "Cannot calculate platform weights"
        else:
            status = "OK"
            message = f"Ready for Star Schema. Weights: {len(weights)} platforms."

        result = HandshakeResult(
            engine_name="Star Schema",
            status=status,
            timestamp=datetime.now().isoformat(),
            files_found=files_found,
            files_missing=files_missing,
            message=message
        )

        self._log_audit("HANDSHAKE", "Star Schema", status, message)
        return result

    def handshake_studio_engine(self) -> HandshakeResult:
        """Handshake with Studio Engine

        Verifies:
        - Studio engine files exist
        - Parent-subsidiary mapping available
        """
        files_found = []
        files_missing = []

        studio_files = [
            STUDIO_ENGINE_DIR / "studio_engine.py",
            STUDIO_ENGINE_DIR / "studio_parent_subsidiaries.json",
        ]

        for f in studio_files:
            if f.exists():
                files_found.append(str(f))
            else:
                files_missing.append(str(f))

        if files_missing:
            status = "WARN"
            message = f"Some studio files missing"
        else:
            status = "OK"
            message = "Studio Engine ready for revenue calculations"

        result = HandshakeResult(
            engine_name="Studio Engine",
            status=status,
            timestamp=datetime.now().isoformat(),
            files_found=files_found,
            files_missing=files_missing,
            message=message
        )

        self._log_audit("HANDSHAKE", "Studio Engine", status, message)
        return result

    def handshake_schig(self) -> HandshakeResult:
        """Handshake with SCHIG daily collector

        Verifies:
        - SCHIG script exists
        - Data refresh log available
        """
        files_found = []
        files_missing = []

        schig_file = FRESH_IN_DIR / "schig.py"
        if schig_file.exists():
            files_found.append(str(schig_file))
        else:
            files_missing.append(str(schig_file))

        # Check last refresh
        last_refresh = None
        if REFRESH_LOG_FILE.exists():
            try:
                with open(REFRESH_LOG_FILE) as f:
                    log = json.load(f)
                    last_refresh = log.get("timestamp", "")
            except Exception:
                pass

        if files_missing:
            status = "WARN"
            message = "SCHIG script not found"
        else:
            status = "OK"
            message = f"SCHIG ready. Last refresh: {last_refresh or 'Never'}"

        result = HandshakeResult(
            engine_name="SCHIG",
            status=status,
            timestamp=datetime.now().isoformat(),
            files_found=files_found,
            files_missing=files_missing,
            message=message
        )

        self._log_audit("HANDSHAKE", "SCHIG", status, message)
        return result

    def handshake_abstract_engine(self) -> HandshakeResult:
        """Handshake with Abstract Engine (X-features)"""
        files_found = []
        files_missing = []

        abstract_file = ABSTRACT_ENGINE_DIR / "ABSTRACT_ENGINE_V1.py"
        if abstract_file.exists():
            files_found.append(str(abstract_file))
        else:
            files_missing.append(str(abstract_file))

        status = "OK" if not files_missing else "WARN"
        message = "Abstract Engine ready" if status == "OK" else "Abstract Engine not found"

        result = HandshakeResult(
            engine_name="Abstract Engine",
            status=status,
            timestamp=datetime.now().isoformat(),
            files_found=files_found,
            files_missing=files_missing,
            message=message
        )

        self._log_audit("HANDSHAKE", "Abstract Engine", status, message)
        return result

    def handshake_all(self) -> Dict[str, HandshakeResult]:
        """Run handshakes with all engines

        Returns:
            Dict mapping engine name to HandshakeResult
        """
        print("=" * 70)
        print("MONEY ENGINE - ALL ENGINE HANDSHAKES")
        print("=" * 70)
        print()

        results = {
            "FC-ALGO-80": self.handshake_fc_algo_80(),
            "Star Schema": self.handshake_star_schema(),
            "Studio Engine": self.handshake_studio_engine(),
            "SCHIG": self.handshake_schig(),
            "Abstract Engine": self.handshake_abstract_engine(),
        }

        # Print summary
        for name, result in results.items():
            status_icon = {"OK": "[OK]", "WARN": "[!!]", "FAIL": "[XX]"}.get(result.status, "[??]")
            print(f"  {status_icon} {name}: {result.message}")

        print()
        print("=" * 70)

        return results

    # =========================================================================
    # FC-ALGO-80 SPECIFIC EXPORTS
    # =========================================================================

    def export_for_fc_algo_80(self) -> Dict[str, Any]:
        """Export platform data in FC-ALGO-80 compatible format

        Returns:
            Dict with platform economics formatted for ML pipeline
        """
        export = {
            "version": self.VERSION,
            "exported_at": datetime.now().isoformat(),
            "platforms": {},
            "weights": self.get_subscriber_weights(),
            "cpms": self.get_all_cpms(),
        }

        for pid, p in self.platform_config.items():
            export["platforms"][pid] = {
                "beta_p": p.get("beta_p", 1.0),
                "ad_tier_pct": p.get("ad_tier_pct", 0),
                "avg_cpm_usd": p.get("avg_cpm_usd", 25.0),
                "ads_per_hour": p.get("ads_per_hour", 4),
                "avg_session_min": p.get("avg_session_min", 60),
                "completion_rate": p.get("completion_rate", 0.7),
            }

        self._log_audit("EXPORT", "FC-ALGO-80", "OK",
                       f"Exported {len(export['platforms'])} platforms")
        return export

    def export_for_star_schema(self) -> Dict[str, Any]:
        """Export platform weights for Star Schema allocation

        Returns:
            Dict with platform weights and availability info
        """
        export = {
            "version": self.VERSION,
            "exported_at": datetime.now().isoformat(),
            "weights": self.get_subscriber_weights(),
            "ad_tier_pcts": {
                pid: p.get("ad_tier_pct", 0)
                for pid, p in self.platform_config.items()
            },
            "subscriber_counts_m": {
                pid: p.get("global_subs_m", 0)
                for pid, p in self.platform_config.items()
            }
        }

        self._log_audit("EXPORT", "Star Schema", "OK",
                       f"Exported weights for {len(export['weights'])} platforms")
        return export

    # =========================================================================
    # AUDIT LOGGING
    # =========================================================================

    def _log_audit(self, action: str, target: str, status: str, message: str):
        """Add entry to audit log"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "target": target,
            "status": status,
            "message": message
        }
        self.audit_log.append(entry)

    def save_audit_log(self):
        """Save audit log to file"""
        try:
            # Append to existing log
            existing = []
            if AUDIT_LOG_FILE.exists():
                with open(AUDIT_LOG_FILE) as f:
                    for line in f:
                        if line.strip():
                            existing.append(line.strip())

            with open(AUDIT_LOG_FILE, 'a') as f:
                for entry in self.audit_log:
                    line = f"{entry['timestamp']} | {entry['action']:12} | {entry['target']:20} | {entry['status']:4} | {entry['message']}\n"
                    f.write(line)

            self.audit_log = []  # Clear after save
            return True
        except Exception as e:
            print(f"[AUDIT] Failed to save: {e}")
            return False

    def get_audit_log(self) -> List[Dict]:
        """Get current audit log entries"""
        return self.audit_log.copy()


# =============================================================================
# CONVENIENCE FUNCTIONS
# =============================================================================

def get_platform_cpm(platform_id: str) -> float:
    """Quick access to platform CPM

    Args:
        platform_id: netflix, prime, disney, etc.

    Returns:
        CPM rate in USD
    """
    interop = MoneyEngineInterop()
    return interop.get_platform_cpm(platform_id)


def get_all_platform_weights() -> Dict[str, float]:
    """Quick access to platform weights

    Returns:
        Dict mapping platform_id to weight
    """
    interop = MoneyEngineInterop()
    return interop.get_subscriber_weights()


def validate_money_engine() -> bool:
    """Validate Money Engine is operational

    Returns:
        True if all handshakes pass
    """
    interop = MoneyEngineInterop()
    results = interop.handshake_all()
    return all(r.status == "OK" for r in results.values())


# =============================================================================
# CLI
# =============================================================================

def main():
    """CLI entry point for testing interop"""
    print()
    print("╔══════════════════════════════════════════════════════════════════════════════╗")
    print("║                    MONEY ENGINE INTEROPERABILITY TEST                        ║")
    print("╚══════════════════════════════════════════════════════════════════════════════╝")
    print()

    interop = MoneyEngineInterop()

    # Run all handshakes
    results = interop.handshake_all()

    # Show platform summary
    print()
    print("PLATFORM ECONOMICS SUMMARY:")
    print("-" * 70)
    weights = interop.get_subscriber_weights()
    cpms = interop.get_all_cpms()

    for pid in sorted(interop.platform_config.keys()):
        p = interop.platform_config[pid]
        print(f"  {pid:12} | Subs: {p.get('global_subs_m', 0):6.0f}M | "
              f"Weight: {weights.get(pid, 0)*100:5.1f}% | "
              f"CPM: ${cpms.get(pid, 0):5.2f} | "
              f"Ad Tier: {p.get('ad_tier_pct', 0)*100:4.0f}%")

    print()

    # Export samples
    print("FC-ALGO-80 EXPORT SAMPLE:")
    print("-" * 70)
    fc_export = interop.export_for_fc_algo_80()
    print(f"  Version: {fc_export['version']}")
    print(f"  Platforms: {len(fc_export['platforms'])}")
    print(f"  Total weight: {sum(fc_export['weights'].values()):.2f}")

    print()

    # Save audit log
    interop.save_audit_log()
    print(f"Audit log saved to: {AUDIT_LOG_FILE}")

    # Return status
    all_ok = all(r.status == "OK" for r in results.values())
    print()
    print(f"OVERALL STATUS: {'[OK] All systems ready' if all_ok else '[!!] Some warnings detected'}")

    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
