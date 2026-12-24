"""`hfm asset ...`: SHA-256 content-addressed upload to HFM asset staging & mission.toml registration."""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import shutil
import tarfile
import tempfile
from pathlib import Path
from typing import Any

from hfm_cli import config, http_client, schema
from hfm_cli.output import EXIT_FAILED, die, emit_json_or_text, note


def _auth_ctx(args: argparse.Namespace) -> tuple[str, dict[str, str]]:
    profile = getattr(args, "profile", None)
    tok, kind = config.resolve_token(profile, getattr(args, "api_key", None))
    if not tok:
        die("HFM API key or token required. Run `hfm auth set-key <hfm_...>` or set HFM_API_KEY.")
    base = config.hfm_api_base(profile, getattr(args, "api_base", None))
    return base, http_client.auth_headers(tok, kind, config.fingerprint(profile))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def _pack_dir_deterministic(src_dir: Path, out_tgz: Path) -> Path:
    with out_tgz.open("wb") as raw, gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as gz, \
            tarfile.open(fileobj=gz, mode="w") as tar:
        for p in sorted(src_dir.rglob("*")):
            if p.is_symlink():
                die(f"symlinks are forbidden in asset directories: {p}", EXIT_FAILED)
            rel = p.relative_to(src_dir).as_posix()
            ti = tar.gettarinfo(str(p), arcname=rel)
            ti.mtime = 0
            ti.uid = 0
            ti.gid = 0
            ti.uname = ""
            ti.gname = ""
            if p.is_file():
                with p.open("rb") as fh:
                    tar.addfile(ti, fh)
            else:
                tar.addfile(ti)
    return out_tgz


def _append_asset_to_mission_toml(mission_dir: Path, entry: dict[str, Any]) -> None:
    toml_path = mission_dir / "mission.toml"
    if not toml_path.is_file():
        return
    text = toml_path.read_text(encoding="utf-8").rstrip() + "\n\n[[assets]]\n"
    for k in ("id", "kind", "visibility", "mount_path", "sha256", "size_bytes", "extract", "source", "asset_id", "local_path"):
        if k in entry and entry[k] is not None:
            val = entry[k]
            if isinstance(val, bool):
                vstr = "true" if val else "false"
            elif isinstance(val, int):
                vstr = str(val)
            else:
                vstr = json.dumps(str(val), ensure_ascii=False)
            text += f"{k} = {vstr}\n"
    toml_path.write_text(text, encoding="utf-8")


def cmd_push(args: argparse.Namespace) -> int:
    src = Path(args.path).resolve()
    if not src.exists():
        die(f"asset path not found: {src}")
    if not schema.ASSET_ID_RE.fullmatch(args.id):
        die(f"invalid asset id {args.id!r}: must match {schema.ASSET_ID_RE.pattern}")
    default_sub = "models" if args.kind == "model" else "datasets"
    mount_path = args.mount_path or f"/mnt/mission/{default_sub}/{args.id}"
    if not schema.safe_mount_path(mount_path):
        die(f"mount_path must start with '/mnt/mission/' and contain no '..': {mount_path!r}")

    tmp_dir: Path | None = None
    extract = False
    try:
        if src.is_dir():
            tmp_dir = Path(tempfile.mkdtemp(prefix="hfm-asset-"))
            upload_file = _pack_dir_deterministic(src, tmp_dir / f"{args.id}.tar.gz")
            extract = True
            filename = f"{args.id}.tar.gz"
            content_type = "application/gzip"
        else:
            upload_file = src
            extract = bool(args.extract)
            filename = src.name
            content_type = "application/octet-stream"

        sha256 = _sha256_file(upload_file)
        size_bytes = upload_file.stat().st_size
        note(f"asset {args.id}: {size_bytes} bytes, sha256={sha256[:16]}...")

        if args.dry_run:
            out = {
                "dry_run": True,
                "id": args.id,
                "kind": args.kind,
                "visibility": args.visibility,
                "mount_path": mount_path,
                "sha256": sha256,
                "size_bytes": size_bytes,
                "extract": extract,
                "filename": filename,
            }
            emit_json_or_text(out, f"[dry-run] would presign & upload {filename} ({size_bytes} bytes, sha256={sha256})")
            return 0

        base, hdrs = _auth_ctx(args)
        presign_req = {
            "assetName": args.id,
            "kind": args.kind,
            "visibility": args.visibility,
            "filename": filename,
            "sha256": sha256,
            "sizeBytes": size_bytes,
            "contentType": content_type,
        }
        presign = http_client.request_json("POST", f"{base}/assets/presign", headers=hdrs, payload=presign_req)
        asset_id = presign.get("assetId")
        oss_uri = presign.get("ossUri")
        already = bool(presign.get("alreadyExists"))

        if already:
            note(f"deduplicated: sha256 {sha256[:16]}... already staged ({oss_uri})")
        else:
            upload_url = presign.get("uploadUrl")
            if not upload_url:
                die(f"server did not return uploadUrl: {presign}", EXIT_FAILED)
            put_hdrs = dict(presign.get("uploadHeaders") or {})
            put_hdrs.setdefault("Content-Type", content_type)
            note(f"uploading {size_bytes} bytes directly to HFM asset staging ...")
            http_client.put_file_presigned(upload_url, upload_file, headers=put_hdrs)
            complete = http_client.request_json(
                "POST", f"{base}/assets/{asset_id}/complete", headers=hdrs, payload={"sha256": sha256, "sizeBytes": size_bytes}
            )
            oss_uri = complete.get("ossUri") or oss_uri

        entry = {
            "id": args.id,
            "kind": args.kind,
            "visibility": args.visibility,
            "mount_path": mount_path,
            "sha256": sha256,
            "size_bytes": size_bytes,
            "extract": extract,
            "source": oss_uri,
            "asset_id": str(asset_id) if asset_id is not None else None,
            "local_path": str(src),
        }
        if args.mission_dir:
            _append_asset_to_mission_toml(Path(args.mission_dir).resolve(), entry)
            note(f"registered [[assets]] entry {args.id!r} into {Path(args.mission_dir) / 'mission.toml'}")

        emit_json_or_text(
            {"asset": entry, "deduplicated": already},
            f"asset ready: id={args.id} asset_id={asset_id} source={oss_uri} mount={mount_path}"
            + (" (dedup hit)" if already else ""),
        )
        return 0
    finally:
        if tmp_dir:
            shutil.rmtree(tmp_dir, ignore_errors=True)


def cmd_list(args: argparse.Namespace) -> int:
    base, hdrs = _auth_ctx(args)
    data = http_client.request_json("GET", f"{base}/assets", headers=hdrs)
    items = data.get("items") if isinstance(data, dict) else (data if isinstance(data, list) else [])
    quota = data.get("quota") if isinstance(data, dict) else None
    lines: list[str] = []
    if quota:
        used_gb = (quota.get("usedBytes") or 0) / (1024**3)
        cap_gb = (quota.get("maxBytes") or 0) / (1024**3)
        lines.append(f"Quota: {used_gb:.2f} / {cap_gb:.1f} GiB  (unlinked assets expire after {quota.get('ttlDays', 14)} days)")
    if not items:
        lines.append("(no uploaded assets)")
    else:
        lines.append(f"{'ID':<8} {'NAME':<24} {'KIND':<8} {'VIS':<7} {'STATUS':<10} {'BYTES':<12} {'SHA256':<16}")
        for it in items:
            lines.append(
                f"{str(it.get('id','')):<8} {str(it.get('assetName','')):<24} {str(it.get('kind','')):<8} "
                f"{str(it.get('visibility','')):<7} {str(it.get('status','')):<10} "
                f"{str(it.get('sizeBytes',0)):<12} {str(it.get('sha256',''))[:16]:<16}"
            )
    emit_json_or_text(data, "\n".join(lines))
    return 0


def cmd_delete(args: argparse.Namespace) -> int:
    base, hdrs = _auth_ctx(args)
    data = http_client.request_json("DELETE", f"{base}/assets/{args.asset_id}", headers=hdrs)
    emit_json_or_text(data, f"deleted asset {args.asset_id}")
    return 0


def add_parser(sub, common: argparse.ArgumentParser) -> None:
    ap = sub.add_parser("asset", help="upload & manage large datasets/models in HFM asset staging")
    asub = ap.add_subparsers(dest="asset_action", required=True, metavar="ACTION")

    p = asub.add_parser("push", parents=[common], help="hash, deduplicate, and upload a dataset/model to HFM asset staging")
    p.add_argument("path", help="local file or directory")
    p.add_argument("--id", required=True, help="asset id (e.g. era5-dev-2020)")
    p.add_argument("--kind", choices=schema.ASSET_KINDS, required=True)
    p.add_argument("--visibility", choices=schema.ASSET_VISIBILITIES, default="public")
    p.add_argument("--mount-path", help="read-only mount path inside sandbox (default: /mnt/mission/<datasets|models>/<id>)")
    p.add_argument("--extract", action="store_true", help="extract single archive file on materialization")
    p.add_argument("--mission-dir", help="automatically append [[assets]] entry to <mission_dir>/mission.toml")
    p.add_argument("--dry-run", action="store_true")
    p.set_defaults(func=cmd_push)

    p = asub.add_parser("list", parents=[common], help="list uploaded assets and 100 GB quota usage")
    p.set_defaults(func=cmd_list)

    p = asub.add_parser("delete", parents=[common], help="delete an unlinked staged asset")
    p.add_argument("asset_id")
    p.set_defaults(func=cmd_delete)
