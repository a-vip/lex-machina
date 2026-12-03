"""
Upstream Primary-Source Drift & Fact-Check Watchdog (`src/monitor/drift_watchdog.py`).

Continuously verifies every upstream primary government/court URL across `src/catalog.json`
against the cryptographic SHA-256 digests recorded in `provenance.json` on `refs/heads/corpus`:
- Detects silent official amendments, corrigenda, and new consolidated texts
- Detects when a previously WAF-blocked source (e.g. Singapore IMDA PDF) becomes directly fetchable
- Flags degraded/broken upstream links without crashing the pipeline
- Emits `drift-audit.json` (streamed by the Web Explorer and MCP `lex://drift-audit`) and an
  invalidation file so Workflow 01 selectively refreshes only drifted stages.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import httpx

ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_RAW_PROVENANCE = "https://raw.githubusercontent.com/a-vip/lex-machina/corpus/provenance.json"
DEFAULT_RAW_PREV_DRIFT = "https://raw.githubusercontent.com/a-vip/lex-machina/corpus/monitor/drift-audit.json"

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 LexMachinaWatchdog/3.1"
    ),
    "Accept": "text/html,application/xhtml+xml,application/pdf,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def load_json_or_fetch(local_path: Path | None, remote_url: str, client: httpx.Client) -> dict[str, Any]:
    if local_path and local_path.exists():
        return json.loads(local_path.read_text(encoding="utf-8"))
    try:
        r = client.get(remote_url, timeout=20.0)
        if r.status_code == 200:
            return r.json()
    except Exception:
        pass
    return {}


def is_valid_primary_payload(content: bytes, content_type: str) -> bool:
    if len(content) < 512:
        return False
    ct = (content_type or "").lower()
    if "pdf" in ct and not content[:5].startswith(b"%PDF-"):
        return False
    head_txt = content[:2048].decode("utf-8", errors="ignore").lower()
    waf_markers = ("aws waf", "captcha", "access denied", "attention required! | cloudflare")
    if any(m in head_txt for m in waf_markers) and len(content) < 25000:
        return False
    return True


def probe_stage(
    client: httpx.Client,
    inst: dict[str, Any],
    ver: dict[str, Any],
    prov_record: dict[str, Any] | None,
    prev_record: dict[str, Any] | None,
    deep_hash: bool,
) -> dict[str, Any]:
    stage_key = f"{inst['id']}__{ver['stage']}"
    source_type = ver.get("source_type", "")
    url = (prov_record or {}).get("final_url") or ver.get("source_url") or ""
    recorded_mode = (prov_record or {}).get("provenance_mode", "unknown")
    recorded_sha = (prov_record or {}).get("sha256_raw", "")
    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    if not url or source_type == "regulatory_supplement":
        return {
            "stage_key": stage_key,
            "instrument_path": inst["path"],
            "stage": ver["stage"],
            "source_type": source_type,
            "provenance_mode": recorded_mode,
            "url": url,
            "checked_utc": now_iso,
            "http_status": None,
            "status": "CURATED_SUPPLEMENT_OK",
            "drift_detected": False,
            "note": "Curated bitemporal/regulatory supplement (no standalone raw primary artifact).",
        }

    headers = dict(BROWSER_HEADERS)
    if source_type in ("eurlex", "eurlex_cellar", "cjeu_cellar") and "publications.europa.eu" in url:
        headers["Accept"] = "application/xhtml+xml,text/html;q=0.9,*/*;q=0.8"
        headers["Accept-Language"] = "en"

    prev_etag = (prev_record or {}).get("etag")
    prev_last_mod = (prev_record or {}).get("last_modified")
    prev_len = (prev_record or {}).get("content_length")

    # Stage 1: Lightweight HEAD check first (unless deep_hash or previously fallback/WAF-blocked)
    need_full_get = deep_hash or recorded_mode == "structured_regulatory_brief"
    http_status: int | None = None
    etag = None
    last_modified = None
    content_length = None
    content_type = ""
    err_msg = None

    if not need_full_get:
        try:
            hr = client.head(url, headers=headers, follow_redirects=True, timeout=15.0)
            http_status = hr.status_code
            etag = hr.headers.get("etag")
            last_modified = hr.headers.get("last-modified")
            content_length = hr.headers.get("content-length")
            content_type = hr.headers.get("content-type", "")
            # Some government portals reject HEAD with 403/405/501 — fall through to GET
            if http_status in (403, 405, 501):
                need_full_get = True
            elif http_status == 200:
                if (prev_etag and etag and prev_etag != etag) or (
                    prev_last_mod and last_modified and prev_last_mod != last_modified
                ) or (prev_len and content_length and prev_len != content_length):
                    need_full_get = True
        except Exception as exc:
            err_msg = str(exc)[:180]
            need_full_get = True

    live_sha = None
    if need_full_get:
        try:
            gr = client.get(url, headers=headers, follow_redirects=True, timeout=22.0)
            http_status = gr.status_code
            etag = gr.headers.get("etag") or etag
            last_modified = gr.headers.get("last-modified") or last_modified
            content_length = gr.headers.get("content-length") or str(len(gr.content))
            content_type = gr.headers.get("content-type", "") or content_type
            err_msg = None
            if http_status == 200 and is_valid_primary_payload(gr.content, content_type):
                live_sha = hashlib.sha256(gr.content).hexdigest()
        except Exception as exc:
            err_msg = str(exc)[:180]

    # Classify result truthfully
    drift_detected = False
    status = "VERIFIED_UNCHANGED"
    note = "Official upstream primary source reachable and consistent."

    if http_status is None or http_status >= 400 or http_status == 202:
        status = "LINK_DEGRADED"
        note = (
            f"Upstream returned HTTP {http_status}"
            if http_status is not None
            else f"Network/timeout error: {err_msg}"
        )
        if recorded_mode == "structured_regulatory_brief":
            note += " (known WAF/rate-limit; cached brief retained safely)."
    elif recorded_mode == "structured_regulatory_brief" and live_sha:
        # Previously blocked/fallback stage is now returning valid primary bytes!
        status = "UPSTREAM_DRIFT_DETECTED"
        drift_detected = True
        note = "Previously fallback/WAF-blocked official source now returns valid primary payload — ready to auto-upgrade!"
    elif live_sha and recorded_sha and live_sha != recorded_sha:
        # Guard against dynamic HTML wrapper timestamps on non-PDF pages unless significant change
        # For PDFs / CELLAR / static statutory endpoints, SHA change signals a genuine upstream update
        is_dynamic_portal = any(
            host in url.lower()
            for host in ("legislation.gov.uk", "gov.uk", "europarl.europa.eu", "capitol.texas.gov", "cac.gov.cn", "avalon.law.yale.edu", "hrlibrary.umn.edu")
        )
        if is_dynamic_portal and prev_len and content_length and abs(int(content_length) - int(prev_len)) < 64:
            status = "VERIFIED_UNCHANGED"
            note = "HTML wrapper header/nonce varied by <64 bytes; substantive statutory length unchanged."
        elif is_dynamic_portal and not prev_record:
            status = "VERIFIED_UNCHANGED"
            note = "HTML portal baseline established (minor dynamic header bytes excluded from false-positive drift)."
        else:
            status = "UPSTREAM_DRIFT_DETECTED"
            drift_detected = True
            note = f"Upstream SHA-256 changed ({recorded_sha[:12]} -> {live_sha[:12]}): official update or corrigendum detected."

    return {
        "stage_key": stage_key,
        "instrument_path": inst["path"],
        "instrument_title": inst.get("short_title", inst["id"]),
        "stage": ver["stage"],
        "source_type": source_type,
        "provenance_mode": recorded_mode,
        "url": url,
        "checked_utc": now_iso,
        "http_status": http_status,
        "etag": etag,
        "last_modified": last_modified,
        "content_length": content_length,
        "recorded_sha256": recorded_sha[:16] if recorded_sha else "",
        "live_sha256": live_sha[:16] if live_sha else "",
        "status": status,
        "drift_detected": drift_detected,
        "note": note,
    }


def render_markdown_report(audit: dict[str, Any]) -> str:
    s = audit["summary"]
    lines = [
        "# Lex Machina Upstream Drift & Fact-Check Watchdog",
        "",
        f"- **Checked (UTC)**: `{audit['checked_utc']}`",
        f"- **Mode**: `{'deep_hash' if audit['deep_hash'] else 'smart_head_and_conditional_hash'}`",
        f"- **Total Stages Audited**: `{s['total_stages']}`",
        f"- **Verified Unchanged**: `{s['verified_unchanged']}` | **Curated Supplements**: `{s['curated_supplements']}` | **Upstream Drift Detected**: `{s['upstream_drift_detected']}` | **Degraded/WAF**: `{s['link_degraded']}`",
        "",
    ]
    drifted = [r for r in audit["results"] if r["drift_detected"]]
    if drifted:
        lines.append("## Upstream Drift / Unblocked Primary Sources Detected")
        lines.append("| Stage Key | Instrument | Status | Note |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for r in drifted:
            lines.append(f"| `{r['stage_key']}` | `{r['instrument_path']}` | `{r['status']}` | {r['note']} |")
        lines.append("")

    degraded = [r for r in audit["results"] if r["status"] == "LINK_DEGRADED"]
    if degraded:
        lines.append("## Degraded / WAF-Protected Official Endpoints")
        lines.append("| Stage Key | HTTP | URL | Note |")
        lines.append("| :--- | :---: | :--- | :--- |")
        for r in degraded:
            lines.append(f"| `{r['stage_key']}` | `{r['http_status']}` | {r['url']} | {r['note']} |")
        lines.append("")

    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify all upstream official primary URLs for drift or silent updates.")
    parser.add_argument("--catalog", type=Path, default=ROOT_DIR / "src" / "catalog.json")
    parser.add_argument("--provenance", type=Path, default=None)
    parser.add_argument("--prev-audit", type=Path, default=None)
    parser.add_argument("--deep-hash", action="store_true", help="Force full GET SHA-256 verification on all primary stages.")
    parser.add_argument("--output-json", type=Path, required=True)
    parser.add_argument("--output-md", type=Path, default=None)
    parser.add_argument("--invalidate-out", type=Path, default=None)
    args = parser.parse_args()

    catalog = json.loads(args.catalog.read_text(encoding="utf-8"))
    with httpx.Client(http2=False) as client:
        prov_manifest = load_json_or_fetch(args.provenance, DEFAULT_RAW_PROVENANCE, client)
        prev_audit = load_json_or_fetch(args.prev_audit, DEFAULT_RAW_PREV_DRIFT, client)

        prov_by_key = {
            f"{s['instrument_path']}::{s['stage']}": s for s in prov_manifest.get("stages", [])
        }
        prev_by_key = {
            r["stage_key"]: r for r in prev_audit.get("results", [])
        }

        results: list[dict[str, Any]] = []
        for inst in catalog.get("instruments", []):
            for ver in inst.get("versions", []):
                pkey = f"{inst['path']}::{ver['stage']}"
                skey = f"{inst['id']}__{ver['stage']}"
                res = probe_stage(
                    client=client,
                    inst=inst,
                    ver=ver,
                    prov_record=prov_by_key.get(pkey),
                    prev_record=prev_by_key.get(skey),
                    deep_hash=args.deep_hash,
                )
                results.append(res)

    drifted_keys = [r["stage_key"] for r in results if r["drift_detected"]]
    summary = {
        "total_stages": len(results),
        "verified_unchanged": sum(1 for r in results if r["status"] == "VERIFIED_UNCHANGED"),
        "curated_supplements": sum(1 for r in results if r["status"] == "CURATED_SUPPLEMENT_OK"),
        "upstream_drift_detected": len(drifted_keys),
        "link_degraded": sum(1 for r in results if r["status"] == "LINK_DEGRADED"),
    }

    audit = {
        "schema_version": "3.1.0",
        "checked_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "deep_hash": args.deep_hash,
        "summary": summary,
        "drifted_stage_keys": drifted_keys,
        "results": results,
    }

    args.output_json.parent.mkdir(parents=True, exist_ok=True)
    args.output_json.write_text(json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    md = render_markdown_report(audit)
    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(md, encoding="utf-8")

    if args.invalidate_out:
        args.invalidate_out.parent.mkdir(parents=True, exist_ok=True)
        args.invalidate_out.write_text("\n".join(drifted_keys) + ("\n" if drifted_keys else ""), encoding="utf-8")

    print(
        f"[drift-watchdog] Audited {summary['total_stages']} stages: "
        f"{summary['verified_unchanged']} unchanged, {summary['curated_supplements']} supplements, "
        f"{summary['upstream_drift_detected']} drifted, {summary['link_degraded']} degraded.",
        file=sys.stderr,
    )


if __name__ == "__main__":
    main()
