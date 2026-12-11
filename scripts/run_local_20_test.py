"""End-to-end local verification with 20 real/mixed CNPJs under ACTOR_TEST_PAY_PER_EVENT=true."""

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STORAGE_DIR = PROJECT_ROOT / "storage_test_20"

# 20-item test suite:
# - 12 major active companies (including 1 masked + 1 non-profit with capital=0)
# - 2 real sanctioned CNPJs from official CEIS/CNEP snapshots
# - 1 real inactive/baixada or non-existent valid-checksum CNPJ
# - 1 valid-checksum non-existent CNPJ (99999999000191)
# - 3 invalid-checksum / malformed CNPJs (must incur $0 PPE charge)
# - 1 duplicate CNPJ (must be deduplicated)
TEST_CNPJS = [
    "00.000.000/0001-91",  # 1. Banco do Brasil (masked)
    "33000167000101",      # 2. Petrobras
    "19131243000197",      # 3. Open Knowledge Brasil (capital=0 association)
    "47960950000121",      # 4. Magazine Luiza
    "33592510000154",      # 5. Vale
    "60701190000104",      # 6. Itaú Unibanco
    "07526557000100",      # 7. Ambev
    "18236120000158",      # 8. Nu Pagamentos (Nubank)
    "03361252000134",      # 9. Ebazar / Mercado Livre
    "16501555000157",      # 10. Stone Pagamentos
    "84429695000111",      # 11. WEG
    "07689002000189",      # 12. Embraer
    "03890190000158",      # 13. CEIS sanctioned company
    "10013491000169",      # 14. CNEP sanctioned company
    "27865757000102",      # 15. Globo Comunicação e Participações
    "99999999000191",      # 16. Valid checksum, non-existent
    "19131243000190",      # 17. Invalid checksum
    "11111111111111",      # 18. Repeated digits (invalid)
    "12345",               # 19. Too short (invalid)
    "19131243000197",      # 20. Duplicate of #3
]


def _run_actor_pass(pass_label: str, input_payload: dict) -> dict:
    kvs_default = STORAGE_DIR / "key_value_stores" / "default"
    dataset_default = STORAGE_DIR / "datasets" / "default"
    charging_log_dir = STORAGE_DIR / "datasets" / "charging-log"

    # Reset per-run default dataset & charging-log, keep named KV store across passes!
    for folder in (kvs_default, dataset_default, charging_log_dir):
        if folder.exists():
            shutil.rmtree(folder)
        folder.mkdir(parents=True, exist_ok=True)

    (kvs_default / "INPUT.json").write_text(json.dumps(input_payload, indent=2), encoding="utf-8")

    env = os.environ.copy()
    env["APIFY_LOCAL_STORAGE_DIR"] = str(STORAGE_DIR)
    env["ACTOR_TEST_PAY_PER_EVENT"] = "true"
    env["ACTOR_USE_CHARGING_LOG_DATASET"] = "true"

    # Measure peak RSS via psutil inside a wrapper invocation
    wrapper_code = (
        "import asyncio, psutil, os, time, tracemalloc\n"
        "from src.main import main\n"
        "tracemalloc.start()\n"
        "t0 = time.perf_counter()\n"
        "try:\n"
        "    asyncio.run(main())\n"
        "except SystemExit as exc:\n"
        "    if exc.code not in (None, 0): raise\n"
        "finally:\n"
        "    elapsed = time.perf_counter() - t0\n"
        "    cur, peak = tracemalloc.get_traced_memory()\n"
        "    rss_mb = psutil.Process(os.getpid()).memory_info().rss / (1024 * 1024)\n"
        "    print(f'__METRICS__ elapsed={elapsed:.3f} peak_py_mb={peak/(1024*1024):.2f} rss_mb={rss_mb:.2f}', flush=True)"
    )

    t_start = time.perf_counter()
    proc = subprocess.run(
        [sys.executable, "-c", wrapper_code],
        cwd=str(PROJECT_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    wall_elapsed = time.perf_counter() - t_start

    if proc.returncode != 0:
        print(f"[{pass_label}] FAILED (exit={proc.returncode})")
        print(proc.stdout)
        print(proc.stderr)
        sys.exit(proc.returncode)

    metrics = {"wall_elapsed": wall_elapsed, "elapsed": wall_elapsed, "peak_py_mb": 0.0, "rss_mb": 0.0}
    for line in proc.stdout.splitlines():
        if "__METRICS__" in line:
            tail = line.split("__METRICS__", 1)[1].strip()
            for part in tail.split():
                k, v = part.split("=")
                metrics[k] = float(v)

    records = []
    if dataset_default.exists():
        for p in sorted(dataset_default.glob("*.json")):
            if p.name == "__metadata__.json":
                continue
            records.append(json.loads(p.read_text(encoding="utf-8")))

    charges = []
    if charging_log_dir.exists():
        for p in sorted(charging_log_dir.glob("*.json")):
            if p.name == "__metadata__.json":
                continue
            charges.append(json.loads(p.read_text(encoding="utf-8")))

    return {
        "label": pass_label,
        "metrics": metrics,
        "records": records,
        "charges": charges,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
    }


def main() -> None:
    if STORAGE_DIR.exists():
        shutil.rmtree(STORAGE_DIR)
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)

    payload = {
        "cnpjs": TEST_CNPJS,
        "maxConcurrency": 3,
        "includeSanctions": True,
        "sanctionsCacheTtlDays": 7,
        "sanctionsCacheStoreName": "brazil-kyb-sanctions-cache",
        "contactEmail": "audit@microgold.dev",
    }

    print("=== Pass 1: Cold Cache (downloads CEIS/CNEP + 20 CNPJs) ===")
    pass1 = _run_actor_pass("cold_cache", payload)
    print(pass1["stderr"] or pass1["stdout"])

    print("\n=== Pass 2: Warm KV Cache (reuses 7-day KV Store + 20 CNPJs) ===")
    pass2 = _run_actor_pass("warm_cache", payload)
    print(pass2["stderr"] or pass2["stdout"])

    for res in (pass1, pass2):
        records = res["records"]
        charges = res["charges"]
        m = res["metrics"]
        by_status = {}
        sanctioned = []
        sources = {}
        for r in records:
            st = r.get("status", "unknown")
            by_status[st] = by_status.get(st, 0) + 1
            if r.get("sanction_match") is True:
                sanctioned.append((r["cnpj"], r.get("razao_social"), r.get("risk_score"), r.get("risk_flags")))
            src = r.get("source")
            if src:
                sources[src] = sources.get(src, 0) + 1

        kyb_charges = [c for c in charges if c.get("event_name") == "kyb-company-check"]
        cu_used = (m["elapsed"] / 3600.0) * 0.25  # 256 MB = 0.25 GB -> 0.25 CU/hour
        est_platform_cost_usd = cu_used * 0.30     # ~$0.30 / CU standard Apify reference
        ok_count = by_status.get("ok", 0)
        print(f"\n--- Summary [{res['label']}] ---")
        print(f"Elapsed: {m['elapsed']:.2f}s | Peak Python mem: {m['peak_py_mb']:.2f} MB | Process RSS: {m['rss_mb']:.2f} MB")
        print(f"Unique records pushed: {len(records)} (from {len(TEST_CNPJS)} input CNPJs)")
        print(f"Status breakdown: {by_status}")
        print(f"Provider breakdown: {sources}")
        print(f"PPE kyb-company-check charges: {len(kyb_charges)} (expected ok_count={ok_count}, total charging-log entries={len(charges)})")
        print(f"Sanctioned matches found ({len(sanctioned)}): {sanctioned}")
        print(f"Estimated CU (256 MB): {cu_used:.6f} CU (~${est_platform_cost_usd:.6f} for {ok_count} ok companies)")
        if ok_count > 0:
            per_1000_sec = (m["elapsed"] / ok_count) * 1000.0
            per_1000_cu = (per_1000_sec / 3600.0) * 0.25
            per_1000_cost = per_1000_cu * 0.30
            print(f"Extrapolated per 1,000 ok companies: {per_1000_sec:.1f}s | {per_1000_cu:.4f} CU | ~${per_1000_cost:.4f} compute")

        # Hard assertions for Phase A acceptance
        assert len(records) == 19, f"Expected 19 deduplicated records, got {len(records)}"
        assert by_status.get("invalid_checksum") == 3, f"Expected 3 invalid_checksum, got {by_status}"
        assert len(kyb_charges) == ok_count, f"PPE charge mismatch: {len(kyb_charges)} kyb charges != {ok_count} ok records"
        assert len(sanctioned) >= 2, f"Expected >=2 sanctioned matches (CEIS+CNEP), got {sanctioned}"
        assert m["peak_py_mb"] < 120.0, f"Peak Python memory too high for 256 MB container: {m['peak_py_mb']:.2f} MB"
        assert m["rss_mb"] < 180.0, f"Process RSS too high for 256 MB container: {m['rss_mb']:.2f} MB"

    # Verify Open Knowledge Brasil (19131243000197) did NOT get penalized for capital=0
    okb = next(r for r in pass2["records"] if r["cnpj"] == "19131243000197")
    assert okb["risk_score"] == 0, f"Open Knowledge Brasil should score 0, got {okb}"
    print("\nALL PHASE A ASSERTIONS PASSED!")


if __name__ == "__main__":
    main()
