# Talent Engine - ALGO 95.4 Compliance
## VERSION 27.54 | ALGO 95.4 | ViewerDBX Bus v1.0 | SCHEMA V27.00

---

## ROLE: AGENT (Does Work)

Talent Engine computes director_track and cast_track using EWMA (Exponential Weighted Moving Average).

---

## VIEWERDBX BUS INTEGRATION

```python
from viewerdbx_bus import get_bus

bus = get_bus()
bfd_path = bus.resolve_path("bfd")
external_data_path = bus.resolve_path("external_data")
# Publish talent metrics
bus.send_signal("ALGO Engine", SignalType.DATA_READY, {"type": "talent_metrics"})
```

### Component Registration
- **Name**: Talent
- **Role**: AGENT
- **Provides**: talent_metrics, cast_analysis
- **Requires**: bfd, external_data

---

## MANDATORY EXECUTION CONSTRAINTS

### GPU Enforcement
- GPU execution is **MANDATORY**
- Use `cudf` not `pandas`

### Talent Track Formula
```python
director_track = EWMA(director's last 5 titles, decay=0.6)
cast_track = EWMA(avg of top 3 cast's last 5 titles, decay=0.6)
```

---

## FOUR RULES ENFORCEMENT

| Rule | Requirement |
|------|-------------|
| V1 | EWMA computation verified |
| V2 | Talent scores checksummed |
| V3 | Computation logged |
| V4 | Machine-computed |

---

## ANTI-CHEAT RULES

| FORBIDDEN | WHY |
|-----------|-----|
| `views_*` in features | Data leakage |
| `pd.read_parquet()` | CPU fallback |

---

## RALPH INTEGRATION

Uses Ralph's autonomous development loop with ViewerDBX Bus.

---

**Synced with**: `ALGO Engine/ALGO_95.4_SPEC.md`
**Bus Version**: 1.0
