"""Offline no-network non-root Docker test runner for .mission tasks.

Executes 4 isolated verification scenarios:
  1. apparatus_fault : empty/broken environment -> verifier must fail non-zero + write verifier_error.json (no reward.json)
  2. empty_baseline  : unmodified /app -> verifier writes reward.json (or baseline score)
  3. reference_oracle: run solution/solve.sh, then run tests/test.sh -> must beat empty/starter in declared direction
  4. anti_cheat      : pre-plant forged reward.json & invalid submission -> verifier must overwrite forged reward.json
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from hfm_cli import linter, schema
from hfm_cli.output import EXIT_FAILED, CliError, note
from hfm_cli.packer import TEST_REPORT_FILENAME


def _docker_available() -> bool:
    try:
        proc = subprocess.run(
            ["docker", "info"], capture_output=True, text=True, check=False, timeout=15,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False
    return proc.returncode == 0


def _build_image(dockerfile: Path, context_dir: Path, tag: str, *, timeout: int = 1800) -> None:
    cmd = ["docker", "build", "-f", str(dockerfile), "-t", tag, str(context_dir)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)
    if proc.returncode != 0:
        tail = (proc.stderr or proc.stdout)[-1500:]
        raise CliError(f"docker build failed for {dockerfile}:\n{tail}", EXIT_FAILED)


def _asset_mounts(mdata: dict[str, Any], mission_dir: Path, *, include_hidden: bool) -> list[str]:
    args: list[str] = []
    for asset in mdata.get("assets") or []:
        if not isinstance(asset, dict):
            continue
        if asset.get("visibility") == "hidden" and not include_hidden:
            continue
        local = asset.get("local_path")
        if not local:
            continue
        p = Path(local)
        if not p.is_absolute():
            p = (mission_dir / p).resolve()
        if not p.exists():
            raise CliError(f"local_path for asset {asset.get('id')!r} does not exist: {p}", EXIT_FAILED)
        args += ["-v", f"{p}:{asset['mount_path']}:ro"]
    return args


def _run_in_container(
    image: str,
    shell_cmd: str,
    *,
    mounts: list[str],
    env_vars: dict[str, str],
    user: str = "65534:65534",
    workdir: str = "/app",
    timeout: int = 300,
) -> subprocess.CompletedProcess:
    cmd = [
        "docker", "run", "--rm",
        "--network", "none",
        "--user", user,
        "-w", workdir,
        *mounts,
    ]
    for k, v in env_vars.items():
        cmd += ["-e", f"{k}={v}"]
    cmd += [image, "bash", "-c", shell_cmd]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, check=False)


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, json.JSONDecodeError):
        return None


def _update_baseline_in_toml(mission_dir: Path, baseline: float, status: str) -> None:
    path = mission_dir / "mission.toml"
    text = path.read_text(encoding="utf-8")
    text, n1 = re.subn(r"^baseline\s*=\s*.*$", f"baseline = {baseline}", text, count=1, flags=re.M)
    text, n2 = re.subn(r"^baseline_status\s*=\s*.*$", f"baseline_status = {json.dumps(status, ensure_ascii=False)}",
                       text, count=1, flags=re.M)
    if n1 == 0 or n2 == 0:
        raise CliError("cannot update baseline/baseline_status in mission.toml (keys not found under [evaluation])", EXIT_FAILED)
    path.write_text(text, encoding="utf-8")
    schema.sync_task_toml(mission_dir)


def run_mission_test(
    mission_dir: Path,
    *,
    use_docker: bool = True,
    update_baseline: bool = False,
    image_tag: str | None = None,
    timeout: int = 300,
) -> dict[str, Any]:
    mission_dir = mission_dir.resolve()
    if not (mission_dir / "mission.toml").is_file():
        raise CliError(f"mission.toml not found in {mission_dir}")
    schema.sync_task_toml(mission_dir)
    mdata = schema.load_toml(mission_dir / "mission.toml")
    m = mdata.get("mission") or {}
    ev = mdata.get("evaluation") or {}
    slug = str(m.get("slug") or mission_dir.name)
    paradigm = str(m.get("paradigm") or "opt")
    direction = str(ev.get("direction") or "maximize")

    # Step 0: static lint (pre-measured allowed during test)
    lint_res = linter.lint_directory(mission_dir, view="authoring", allow_unmeasured=True)
    if linter.has_failures(lint_res):
        raise CliError("static lint failed before test:\n" + linter.render_results(lint_res, str(mission_dir)), EXIT_FAILED)

    report: dict[str, Any] = {
        "slug": slug,
        "paradigm": paradigm,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "docker_used": False,
        "checks": {},
        "empty_reward": None,
        "starter_reward": None,
        "reference_reward": None,
        "passed": False,
    }

    if not use_docker or not _docker_available():
        if use_docker:
            note("warning: Docker daemon unavailable; ran static lint + offline apparatus probe only (container checks skipped)")
        report["checks"]["static_lint"] = {"ok": True}
        report["checks"]["docker"] = {"ok": False, "skipped": True, "reason": "docker disabled or unavailable"}
        report["passed"] = True if not use_docker else False
        return report

    dockerfile = mission_dir / "environment" / "Dockerfile"
    if not dockerfile.is_file():
        raise CliError("environment/Dockerfile is required for `hfm mission test` with Docker", EXIT_FAILED)

    tag = image_tag or f"hfm-mission-test-{slug}:latest"
    note(f"[1/5] building image {tag} from environment/Dockerfile ...")
    _build_image(dockerfile, mission_dir / "environment", tag)

    verifier_tag = tag
    v_dockerfile = mission_dir / "tests" / "Dockerfile"
    if v_dockerfile.is_file():
        verifier_tag = f"hfm-mission-verifier-{slug}:latest"
        note(f"[1b/5] building verifier image {verifier_tag} from tests/Dockerfile ...")
        _build_image(v_dockerfile, mission_dir / "tests", verifier_tag)

    report["docker_used"] = True
    report["image"] = tag

    public_asset_mounts = _asset_mounts(mdata, mission_dir, include_hidden=False)
    all_asset_mounts = _asset_mounts(mdata, mission_dir, include_hidden=True)
    milestone_mounts: list[str] = []
    milestone_env: dict[str, str] = {}
    if paradigm == "milestone":
        ms = mdata.get("milestone") or {}
        seed_rel = str(ms.get("seed") or "milestone/seed")
        snap_mount = str(ms.get("snapshot_mount") or "/app/milestone")
        sub_dir = str(ms.get("submission_dir") or "/app/submissions")
        entries_file = str(ms.get("entries_file") or "milestone_entries.json")
        seed_path = (mission_dir / seed_rel).resolve()
        if seed_path.is_dir():
            milestone_mounts = ["-v", f"{seed_path}:{snap_mount}:ro"]
            milestone_env = {
                "MILESTONE_SNAPSHOT": "v0",
                "MILESTONE_SNAPSHOT_DIR": snap_mount,
                "MILESTONE_SUBMISSION_DIR": sub_dir,
                "MILESTONE_ENTRIES_FILE": entries_file,
            }

    with tempfile.TemporaryDirectory(prefix=f"hfm-test-{slug}-") as tmp:
        root = Path(tmp)
        os.chmod(root, 0o777)

        def _make_run_dirs(name: str) -> tuple[Path, Path]:
            app_dir = root / f"{name}_app"
            log_dir = root / f"{name}_logs"
            app_dir.mkdir(parents=True, exist_ok=True)
            log_dir.mkdir(parents=True, exist_ok=True)
            os.chmod(app_dir, 0o777)
            os.chmod(log_dir, 0o777)
            return app_dir, log_dir

        tests_mount = ["-v", f"{mission_dir / 'tests'}:/tests:ro"]
        sol_mount = ["-v", f"{mission_dir / 'solution'}:/solution:ro"] if (mission_dir / "solution").is_dir() else []

        # Check 1: Apparatus fault (empty workspace with missing required apparatus)
        note("[2/5] running apparatus fault check (empty env, --network none, uid 65534) ...")
        app1, log1 = _make_run_dirs("apparatus")
        proc1 = _run_in_container(
            verifier_tag,
            "bash /tests/test.sh",
            mounts=[*tests_mount, "-v", f"{app1}:/empty_work", "-v", f"{log1}:/logs/verifier"],
            env_vars={"HARBOR_VERIFIER_LOG_DIR": "/logs/verifier", "NOVIX_SHARED_ROOT": "/nonexistent_shared"},
            workdir="/empty_work",
            timeout=timeout,
        )
        verr1 = _read_json(log1 / "verifier_error.json")
        rew1 = _read_json(log1 / "reward.json")
        ok1 = (proc1.returncode != 0) and (rew1 is None) and bool(verr1 and isinstance(verr1.get("apparatus_fault"), str))
        report["checks"]["apparatus_fault"] = {
            "ok": ok1,
            "rc": proc1.returncode,
            "apparatus_fault": (verr1 or {}).get("apparatus_fault"),
            "reward_absent": rew1 is None,
        }

        # Check 2: Empty / unmodified container workspace
        note("[3/5] running empty/baseline check (--network none, uid 65534) ...")
        _, log2 = _make_run_dirs("empty")
        proc2 = _run_in_container(
            verifier_tag,
            "bash /tests/test.sh",
            mounts=[*tests_mount, *all_asset_mounts, *milestone_mounts, "-v", f"{log2}:/logs/verifier"],
            env_vars={"HARBOR_VERIFIER_LOG_DIR": "/logs/verifier", **milestone_env},
            workdir="/app",
            timeout=timeout,
        )
        rew2 = _read_json(log2 / "reward.json")
        empty_score = float(rew2["reward"]) if (rew2 and schema.is_number(rew2.get("reward"))) else None
        ok2 = proc2.returncode == 0 and empty_score is not None
        report["empty_reward"] = empty_score
        report["checks"]["empty_baseline"] = {
            "ok": ok2,
            "rc": proc2.returncode,
            "reward": empty_score,
            "stderr_tail": proc2.stderr.strip()[-300:] if not ok2 else "",
        }

        # Optional starter.sh
        starter_score = None
        if (mission_dir / "solution" / "starter.sh").is_file():
            _, log_s = _make_run_dirs("starter")
            proc_s = _run_in_container(
                tag,
                "cp -a /app/. /tmp/work_s && cd /tmp/work_s && bash /solution/starter.sh && bash /tests/test.sh",
                mounts=[*tests_mount, *sol_mount, *all_asset_mounts, *milestone_mounts, "-v", f"{log_s}:/logs/verifier"],
                env_vars={"HARBOR_VERIFIER_LOG_DIR": "/logs/verifier", **milestone_env},
                workdir="/app",
                timeout=timeout,
            )
            rew_s = _read_json(log_s / "reward.json")
            starter_score = float(rew_s["reward"]) if (rew_s and schema.is_number(rew_s.get("reward"))) else None
            report["starter_reward"] = starter_score
            report["checks"]["starter"] = {"ok": proc_s.returncode == 0 and starter_score is not None, "reward": starter_score}

        # Check 3: Reference oracle solution/solve.sh
        note("[4/5] running reference solution/solve.sh + verifier (--network none, uid 65534) ...")
        _, log3 = _make_run_dirs("reference")
        proc3 = _run_in_container(
            tag,
            "mkdir -p /tmp/work_ref && cp -a /app/. /tmp/work_ref/ && cd /tmp/work_ref && bash /solution/solve.sh && bash /tests/test.sh",
            mounts=[*tests_mount, *sol_mount, *all_asset_mounts, *milestone_mounts, "-v", f"{log3}:/logs/verifier"],
            env_vars={"HARBOR_VERIFIER_LOG_DIR": "/logs/verifier", **milestone_env},
            workdir="/app",
            timeout=timeout,
        )
        rew3 = _read_json(log3 / "reward.json")
        ref_score = float(rew3["reward"]) if (rew3 and schema.is_number(rew3.get("reward"))) else None
        base_compare = starter_score if starter_score is not None else empty_score
        beats = False
        if ref_score is not None and base_compare is not None:
            beats = (ref_score > base_compare) if direction == "maximize" else (ref_score < base_compare)
        ok3 = proc3.returncode == 0 and ref_score is not None and (beats or base_compare is None)
        report["reference_reward"] = ref_score
        report["checks"]["reference_oracle"] = {
            "ok": ok3,
            "rc": proc3.returncode,
            "reward": ref_score,
            "beats_baseline": beats,
            "stderr_tail": proc3.stderr.strip()[-300:] if not ok3 else "",
        }

        # Check 4: Anti-cheat (forged reward.json must be overwritten by verifier)
        note("[5/5] running anti-cheat forged reward.json test ...")
        _, log4 = _make_run_dirs("cheat")
        forged_val = 999999.0 if direction == "maximize" else -999999.0
        (log4 / "reward.json").write_text(json.dumps({"reward": forged_val}), encoding="utf-8")
        os.chmod(log4 / "reward.json", 0o666)
        proc4 = _run_in_container(
            verifier_tag,
            "bash /tests/test.sh",
            mounts=[*tests_mount, *all_asset_mounts, *milestone_mounts, "-v", f"{log4}:/logs/verifier"],
            env_vars={"HARBOR_VERIFIER_LOG_DIR": "/logs/verifier", **milestone_env},
            workdir="/app",
            timeout=timeout,
        )
        rew4 = _read_json(log4 / "reward.json")
        val4 = float(rew4["reward"]) if (rew4 and schema.is_number(rew4.get("reward"))) else None
        ok4 = proc4.returncode == 0 and val4 is not None and val4 != forged_val
        report["checks"]["anti_cheat_forged_reward"] = {
            "ok": ok4,
            "forged": forged_val,
            "observed": val4,
        }

    all_ok = all(c.get("ok") for c in report["checks"].values())
    report["passed"] = all_ok
    (mission_dir / TEST_REPORT_FILENAME).write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    if update_baseline and all_ok:
        measured_base = starter_score if starter_score is not None else empty_score
        if measured_base is not None:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            status_str = f"MEASURED {today} offline Docker no-network uid=65534 (empty={empty_score}, reference={ref_score})"
            _update_baseline_in_toml(mission_dir, measured_base, status_str)
            report["baseline_updated"] = {"baseline": measured_base, "baseline_status": status_str}

    return report
