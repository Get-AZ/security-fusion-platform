from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def sha256_bytes(data: bytes) -> str:
    """Return lowercase hex SHA-256 digest for raw bytes."""
    return hashlib.sha256(data).hexdigest()


class EvidenceExportService:
    """Creates and verifies HMAC-signed evidence bundles for analyst cases."""

    def __init__(self, signing_key: bytes, key_id: str = "hmac-sha256-v1") -> None:
        self.signing_key = signing_key                       # Load from env/secret manager in deployment
        self.key_id = key_id

    def write_bundle(
        self,
        output_dir: str | Path,
        alert_record: dict[str, Any],
        events: list[dict[str, Any]],
        clip_refs: list[dict[str, Any]],
        rule_snapshot: dict[str, Any],
        audit_entries: list[dict[str, Any]],
        exported_by: str,
    ) -> Path:
        """Write case artifacts and a signed manifest.json into output_dir."""
        bundle_dir = Path(output_dir)
        bundle_dir.mkdir(parents=True, exist_ok=True)

        artifacts: dict[str, bytes] = {
            "alert.json": json.dumps(alert_record, indent=2, sort_keys=True).encode("utf-8"),
            "rule_snapshot.json": json.dumps(rule_snapshot, indent=2, sort_keys=True).encode("utf-8"),
            "clip_refs.json": json.dumps(clip_refs, indent=2, sort_keys=True).encode("utf-8"),
            "events.jsonl": ("\n".join(json.dumps(e, sort_keys=True) for e in events) + ("\n" if events else "")).encode("utf-8"),
            "audit_log.jsonl": ("\n".join(json.dumps(a, sort_keys=True) for a in audit_entries) + ("\n" if audit_entries else "")).encode("utf-8"),
        }

        entries: list[dict[str, Any]] = []
        for filename, content in sorted(artifacts.items()):
            (bundle_dir / filename).write_bytes(content)
            entries.append(
                {
                    "file": filename,
                    "bytes": len(content),
                    "sha256": sha256_bytes(content),        # Per-artifact integrity digest
                }
            )

        manifest_payload = {
            "alert_id": alert_record.get("alert_id", "unknown"),
            "exported_by": exported_by,
            "exported_at": datetime.now(timezone.utc).isoformat(),
            "key_id": self.key_id,
            "files": entries,
        }
        canonical_manifest = json.dumps(manifest_payload, sort_keys=True).encode("utf-8")
        signature = hmac.new(self.signing_key, canonical_manifest, hashlib.sha256).hexdigest()

        manifest_doc = {
            **manifest_payload,
            "signature_hmac_sha256": signature,
        }
        manifest_path = bundle_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest_doc, indent=2, sort_keys=True), encoding="utf-8")
        return bundle_dir

    def verify_bundle(self, bundle_dir: str | Path) -> tuple[bool, list[str]]:
        """Verify manifest signature and every file's SHA-256 digest; returns (ok, reasons)."""
        root = Path(bundle_dir)
        manifest_path = root / "manifest.json"
        if not manifest_path.exists():
            return False, ["missing manifest.json"]

        manifest_doc = json.loads(manifest_path.read_text(encoding="utf-8"))
        provided_sig = manifest_doc.get("signature_hmac_sha256", "")
        manifest_payload = {k: v for k, v in manifest_doc.items() if k != "signature_hmac_sha256"}
        canonical_manifest = json.dumps(manifest_payload, sort_keys=True).encode("utf-8")
        expected_sig = hmac.new(self.signing_key, canonical_manifest, hashlib.sha256).hexdigest()

        errors: list[str] = []
        if not hmac.compare_digest(provided_sig, expected_sig):  # Constant-time signature check
            errors.append("manifest HMAC signature mismatch")

        for item in manifest_doc.get("files", []):
            file_path = root / item["file"]
            if not file_path.exists():
                errors.append(f"missing artifact: {item['file']}")
                continue
            actual_hash = sha256_bytes(file_path.read_bytes())
            if actual_hash != item["sha256"]:
                errors.append(f"hash mismatch in {item['file']}")

        return len(errors) == 0, errors