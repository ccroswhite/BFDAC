#!/usr/bin/env python3
"""Persona projection sweep driver.

Iterates personas_manifest.json entries, batches them (8 FIDs per xsim run via
+FIDS), launches run_persona_projection.ps1 detached per batch, then scores
each capture with validate_persona.py.

Usage:
  python utils/run_persona_sweep.py                  # dry-run: list the plan
  python utils/run_persona_sweep.py --launch         # launch detached batches
  python utils/run_persona_sweep.py --score          # score existing captures
  python utils/run_persona_sweep.py --rates 0,1 --personas dcs_vivaldi_apex
"""

from __future__ import annotations
import argparse, json, math, subprocess, sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TB_DIR = REPO / "Xilinx" / "Testbench"
OUT_DIR = REPO / "build" / "voicing_sim4"
PS_RUNNER = TB_DIR / "run_persona_projection.ps1"
VALIDATOR = REPO / "utils" / "validate_persona.py"


def plan_entries(manifest: dict, rates: set[int] | None,
                 personas: set[str] | None) -> list[dict]:
    out = []
    for p in manifest["personas"]:
        if personas and p["key"] not in personas:
            continue
        for f in p["filters"]:
            for rc, r in sorted(f["rates"].items(), key=lambda kv: int(kv[0])):
                rc_i = int(rc)
                if rates and rc_i not in rates:
                    continue
                out.append({
                    "persona": p["key"], "filter": f["key"],
                    "rc": rc_i, "fid": int(r["filter_id"]),
                    "fid_hex": r["filter_id_hex"],
                    "fs_khz": r["sample_rate_hz"] / 1e3,
                })
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", type=Path,
                    default=OUT_DIR / "personas_manifest.json")
    ap.add_argument("--rates", type=str, default=None, help="comma rc list")
    ap.add_argument("--personas", type=str, default=None, help="comma keys")
    ap.add_argument("--nsamp", type=int, default=9000)
    ap.add_argument("--batch", type=int, default=8)
    ap.add_argument("--stim", default="impulse")
    ap.add_argument("--launch", action="store_true")
    ap.add_argument("--score", action="store_true")
    args = ap.parse_args()

    m = json.loads(args.manifest.read_text())
    rates = {int(x) for x in args.rates.split(",")} if args.rates else None
    personas = {x.strip() for x in args.personas.split(",")} if args.personas else None
    entries = plan_entries(m, rates, personas)
    print(f"{len(entries)} persona x rate entries")

    batches = [entries[i:i + args.batch] for i in range(0, len(entries), args.batch)]
    for bi, b in enumerate(batches):
        fids = ",".join(f"{e['fid']:04X}" for e in b)
        cap = TB_DIR / f"cap_sweep_{bi:02d}.txt"
        log = TB_DIR / f"sweep_{bi:02d}.log"
        print(f"batch {bi}: {len(b)} fids -> {cap.name}")
        for e in b:
            print(f"   0x{e['fid']:04X}  {e['persona']}/{e['filter']:<28} "
                  f"rc{e['rc']} {e['fs_khz']:.1f}k")
        if args.launch:
            cmd = [
                "powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", str(PS_RUNNER),
                "-Fids", fids, "-Stim", args.stim, "-Nsamp", str(args.nsamp),
                "-Out", cap.name,
            ]
            subprocess.Popen(
                ["powershell", "-NoProfile", "-Command",
                 f"Start-Process powershell -ArgumentList "
                 f"'-NoProfile','-ExecutionPolicy','Bypass','-File',"
                 f"'{PS_RUNNER}','-Fids','{fids}','-Stim','{args.stim}',"
                 f"'-Nsamp','{args.nsamp}','-Out','{cap.name}' "
                 f"-WindowStyle Hidden -RedirectStandardOutput '{log}'"],
                cwd=str(TB_DIR))
            print(f"   -> launched, log {log}")

    if args.score:
        n_fail = 0
        for bi, b in enumerate(batches):
            cap = TB_DIR / f"cap_sweep_{bi:02d}.txt"
            if not cap.exists():
                print(f"batch {bi}: {cap.name} missing")
                continue
            for e in b:
                try:
                    r = subprocess.run(
                        [sys.executable, str(VALIDATOR),
                         "--manifest", str(args.manifest),
                         "--hex", str(OUT_DIR / "proj.hex"),
                         "--cap", str(cap),
                         "--fid", f"0x{e['fid']:04X}",
                         "--stim", args.stim],
                        capture_output=True, text=True, timeout=120)
                    tail = r.stdout.strip().splitlines()[-1] if r.stdout else r.stderr.strip()[-1:]
                    status = "PASS" if r.returncode == 0 else "FAIL"
                    if r.returncode != 0:
                        n_fail += 1
                    print(f"  [{status}] 0x{e['fid']:04X} {e['persona']}/{e['filter']} :: {tail}")
                except Exception as ex:
                    n_fail += 1
                    print(f"  [ERR ] 0x{e['fid']:04X} {e['persona']}/{e['filter']}: {ex}")
        print(f"sweep score: {n_fail} failures")
        sys.exit(1 if n_fail else 0)


if __name__ == "__main__":
    main()
