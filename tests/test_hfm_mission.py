"""End-to-end & unit test suite for Novix-Lab/hfm.mission."""
from __future__ import annotations

import hashlib
import http.server
import io
import json
import os
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from hfm_cli import cli, config, linter, packer, preview, runner, scaffold, schema  # noqa: E402


class TestSchemaAndLint(unittest.TestCase):
    def test_init_sync_lint_opt(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "demo-opt"
            scaffold.init_mission("demo-opt", d, paradigm="opt", tag="materials")
            res = linter.lint_directory(d, allow_unmeasured=True)
            self.assertFalse(linter.has_failures(res), linter.render_results(res, str(d)))

            # Strict mode must fail while UNMEASURED
            strict = linter.lint_directory(d, allow_unmeasured=False)
            self.assertTrue(any(r.code == "MISSION_EVAL_UNMEASURED" and r.status == "FAIL" for r in strict))

            # Drift detection when task.toml is modified
            tt = d / "task.toml"
            tt.write_text(tt.read_text().replace("gpus = 0", "gpus = 2"), encoding="utf-8")
            drifted = linter.lint_directory(d, allow_unmeasured=True)
            self.assertTrue(any(r.code == "MISSION_TASK_TOML_DRIFT" and r.status == "FAIL" for r in drifted))

            # Sync heals drift
            schema.sync_task_toml(d)
            healed = linter.lint_directory(d, allow_unmeasured=True)
            self.assertFalse(linter.has_failures(healed))

    def test_musl_dockerfile_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "musl-bad"
            scaffold.init_mission("musl-bad", d)
            (d / "environment" / "Dockerfile").write_text("FROM python:3.11-alpine\nWORKDIR /app\n", encoding="utf-8")
            res = linter.lint_directory(d, allow_unmeasured=True)
            self.assertTrue(any(r.code == "MISSION_DOCKER_MUSL_BASE" and r.status == "FAIL" for r in res))

    def test_milestone_scaffold(self):
        with tempfile.TemporaryDirectory() as tmp:
            d_ms = Path(tmp) / "demo-ms"
            scaffold.init_mission("demo-ms", d_ms, paradigm="milestone", tag="math")
            res_ms = linter.lint_directory(d_ms)
            self.assertFalse(linter.has_failures(res_ms), linter.render_results(res_ms, str(d_ms)))

    def test_hidden_asset_requires_clean_sandbox(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "bad-asset"
            scaffold.init_mission("bad-asset", d, clean_verify=False)
            mt = d / "mission.toml"
            mt.write_text(
                mt.read_text()
                + '\n[[assets]]\nid = "secret"\nkind = "dataset"\nvisibility = "hidden"\n'
                + 'mount_path = "/mnt/mission/datasets/secret"\nsha256 = "' + "a" * 64 + '"\n'
                + 'size_bytes = 100\nsource = "oss://bucket/cas/sha256/' + "a" * 64 + '/s.tgz"\n',
                encoding="utf-8",
            )
            res = linter.lint_directory(d, allow_unmeasured=True)
            self.assertTrue(any(r.code == "MISSION_ASSET_INVALID" and r.status == "FAIL" for r in res))


class TestPackerAndViews(unittest.TestCase):
    def test_deterministic_pack_manifest_order_and_tamper_detection(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "det-mission"
            scaffold.init_mission("det-mission", d, clean_verify=True)
            out1 = Path(tmp) / "a.mission"
            out2 = Path(tmp) / "b.mission"
            info1 = packer.pack_mission(d, out_path=out1, view="authoring", allow_unmeasured=True)
            info2 = packer.pack_mission(d, out_path=out2, view="authoring", allow_unmeasured=True)
            self.assertEqual(info1["sha256"], info2["sha256"])
            self.assertEqual(out1.read_bytes(), out2.read_bytes())

            # Manifest must be first regular file entry
            with tarfile.open(out1, "r:gz") as tar:
                reg = [m.name for m in tar.getmembers() if m.isfile()]
                self.assertEqual(reg[0], "det-mission/mission.manifest.json")

            # Public view strips solution/ and tests/hidden/
            pub = Path(tmp) / "pub.mission"
            packer.pack_mission(d, out_path=pub, view="public", allow_unmeasured=True)
            with tarfile.open(pub, "r:gz") as tar:
                names = [m.name for m in tar.getmembers()]
                self.assertFalse(any("/solution/" in n for n in names))
                self.assertFalse(any("/tests/hidden/" in n for n in names))

            insp = packer.inspect_mission(out1)
            self.assertTrue(insp["lint_ok"])

            # Tamper with a file inside the archive and verify lint catches hash mismatch
            tampered = Path(tmp) / "tampered.mission"
            with tarfile.open(out1, "r:gz") as src, tarfile.open(tampered, "w:gz") as dst:
                for m in src.getmembers():
                    if m.isfile():
                        data = src.extractfile(m).read()
                        if m.name.endswith("instruction.md"):
                            data += b"\nTAMPERED\n"
                            m.size = len(data)
                        dst.addfile(m, io.BytesIO(data))
                    else:
                        dst.addfile(m)
            t_res, _ = linter.lint_archive(tampered, allow_unmeasured=True, run_offline_probe=False)
            self.assertTrue(any(r.code == "MISSION_MANIFEST_HASH_MISMATCH" and r.status == "FAIL" for r in t_res))


class TestRunner(unittest.TestCase):
    def test_docker_available_returns_false_when_probe_raises(self):
        for error in (
            FileNotFoundError("docker"),
            OSError("could not launch docker"),
            subprocess.TimeoutExpired(["docker", "info"], timeout=15),
        ):
            with self.subTest(error=type(error).__name__):
                with mock.patch.object(runner.subprocess, "run", side_effect=error) as run:
                    self.assertFalse(runner._docker_available())
                run.assert_called_once_with(
                    ["docker", "info"], capture_output=True, text=True, check=False, timeout=15,
                )

    def test_mission_test_reports_skipped_when_docker_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "docker-unavailable"
            scaffold.init_mission("docker-unavailable", d)
            with mock.patch.object(runner, "_docker_available", return_value=False) as available:
                report = runner.run_mission_test(d, use_docker=True)

        available.assert_called_once_with()
        self.assertFalse(report["passed"])
        self.assertTrue(report["checks"]["docker"]["skipped"])

    def test_mission_test_passes_static_lint_with_docker_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "docker-disabled"
            scaffold.init_mission("docker-disabled", d)
            with mock.patch.object(runner, "_docker_available") as available:
                report = runner.run_mission_test(d, use_docker=False)

        available.assert_not_called()
        self.assertTrue(report["passed"])
        self.assertFalse(report["docker_used"])
        self.assertTrue(report["checks"]["static_lint"]["ok"])


class TestSkillBundleAndExamples(unittest.TestCase):
    def test_skill_bundle_in_sync_and_runs_standalone(self):
        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "sync_skill_bundle.py"), "--check"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

        launcher = ROOT / "skills" / "hfm-mission" / "scripts" / "hfm"
        proc2 = subprocess.run(
            [sys.executable, str(launcher), "--json", "version"],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc2.returncode, 0, proc2.stderr)
        data = json.loads(proc2.stdout)
        self.assertEqual(data["format_version"], "0.1")

        # Verify SKILL.md frontmatter for both skills
        skill_md = (ROOT / "skills" / "hfm-mission" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---\nname: hfm-mission\n"))
        preview_skill_md = (ROOT / "skills" / "hfm-preview" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(preview_skill_md.startswith("---\nname: hfm-preview\n"))
        self.assertIn("hfm preview", preview_skill_md)

    def test_examples_pass_strict_lint_and_docker(self):
        for ex in ("optimization-cpu", "clean-verify-sealed"):
            ex_dir = ROOT / "examples" / ex
            res = linter.lint_directory(ex_dir, allow_unmeasured=False)
            self.assertFalse(linter.has_failures(res), linter.render_results(res, str(ex_dir)))
            if runner._docker_available():
                rep = runner.run_mission_test(ex_dir, use_docker=True, update_baseline=False, timeout=120)
                self.assertTrue(rep["passed"], json.dumps(rep, indent=2))
                self.assertGreater(rep["reference_reward"], rep["starter_reward"])


class _MockHfmHandler(http.server.BaseHTTPRequestHandler):
    seen_requests: list[tuple[str, str]] = []
    uploaded_blobs: dict[str, bytes] = {}
    presign_calls = 0

    def log_message(self, format, *args):
        return

    def _send_json(self, code: int, obj):
        body = json.dumps(obj).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.seen_requests.append(("GET", self.path))
        if self.path == "/api/hfm/v1/auth/whoami":
            self._send_json(200, {"code": "0", "result": {"userId": 42, "email": "alice@hfm.org", "authKind": "hfm_key", "isAdmin": False, "scopes": ["mission:upload", "mission:submit"]}})
        elif self.path.startswith("/api/hfm/v1/missions/101"):
            self._send_json(200, {"code": "0", "result": {"id": 101, "slug": "weighted-bin-packing-cpu", "status": "pending_review", "packageView": "authoring", "paradigm": "opt"}})
        elif self.path.startswith("/api/hfm/v1/debug/ls"):
            self._send_json(200, {"code": "0", "result": {"workspace": "task:99", "entries": [{"name": "reward.json", "type": "file", "size": 24}]}})
        else:
            self._send_json(404, {"code": "404", "message": "not found"})

    def do_POST(self):
        self.seen_requests.append(("POST", self.path))
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        if self.path == "/api/hfm/v1/assets/presign":
            req = json.loads(body.decode("utf-8"))
            sha = req["sha256"]
            type(self).presign_calls += 1
            already = sha in self.uploaded_blobs
            host = f"http://127.0.0.1:{self.server.server_port}"
            self._send_json(200, {
                "code": "0",
                "result": {
                    "assetId": 77,
                    "alreadyExists": already,
                    "ossUri": f"oss://hfm-staging-example/cas/sha256/{sha}/{req['filename']}",
                    "uploadUrl": f"{host}/asset-put/{sha}",
                    "uploadHeaders": {"Content-Type": req.get("contentType", "application/octet-stream")},
                },
            })
        elif self.path == "/api/hfm/v1/assets/77/complete":
            req = json.loads(body.decode("utf-8"))
            self._send_json(200, {"code": "0", "result": {"assetId": 77, "status": "ready", "ossUri": f"oss://hfm-staging-example/cas/sha256/{req['sha256']}/blob"}})
        elif self.path == "/api/hfm/v1/missions":
            self._send_json(200, {"code": "0", "result": {"id": 101, "slug": "weighted-bin-packing-cpu", "status": "pending_review", "archiveSha256": hashlib.sha256(body).hexdigest()}})
        else:
            self._send_json(404, {"code": "404", "message": "not found"})

    def do_PUT(self):
        self.seen_requests.append(("PUT", self.path))
        length = int(self.headers.get("Content-Length", "0"))
        blob = self.rfile.read(length)
        sha = self.path.rsplit("/", 1)[-1]
        self.uploaded_blobs[sha] = blob
        self.send_response(200)
        self.end_headers()


class TestMockApiCli(unittest.TestCase):
    def test_auth_asset_push_dedup_submit_debug(self):
        _MockHfmHandler.seen_requests.clear()
        _MockHfmHandler.uploaded_blobs.clear()
        _MockHfmHandler.presign_calls = 0
        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _MockHfmHandler)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            base = f"http://127.0.0.1:{srv.server_port}"
            with tempfile.TemporaryDirectory() as tmp:
                env_backup = dict(os.environ)
                os.environ["HFM_CONFIG"] = str(Path(tmp) / "cfg.toml")
                os.environ["HFM_API_KEY"] = "hfm_test_1234567890"
                os.environ["HFM_API_BASE"] = base
                try:
                    self.assertEqual(cli.main(["--json", "auth", "whoami"]), 0)
                    # Push asset twice: 1st uploads via presigned PUT, 2nd hits SHA-256 dedup
                    data_file = Path(tmp) / "weights.bin"
                    data_file.write_bytes(b"mock-weights-payload-1234")
                    self.assertEqual(cli.main(["--json", "asset", "push", str(data_file), "--id", "w1", "--kind", "model"]), 0)
                    put_count_1 = sum(1 for m, _ in _MockHfmHandler.seen_requests if m == "PUT")
                    self.assertEqual(put_count_1, 1)
                    self.assertEqual(cli.main(["--json", "asset", "push", str(data_file), "--id", "w1", "--kind", "model"]), 0)
                    put_count_2 = sum(1 for m, _ in _MockHfmHandler.seen_requests if m == "PUT")
                    self.assertEqual(put_count_2, 1)  # deduped!

                    # Submit example mission
                    ex_dir = ROOT / "examples" / "optimization-cpu"
                    out_arc = Path(tmp) / "opt.mission"
                    packer.pack_mission(ex_dir, out_path=out_arc, view="authoring", allow_unmeasured=True)
                    self.assertEqual(cli.main(["--json", "mission", "submit", str(out_arc), "--allow-unmeasured"]), 0)
                    self.assertEqual(cli.main(["--json", "mission", "status", "101"]), 0)
                    self.assertEqual(cli.main(["--json", "debug", "ls", "task:99"]), 0)
                finally:
                    os.environ.clear()
                    os.environ.update(env_backup)
        finally:
            srv.shutdown()
            srv.server_close()

    def test_named_profiles_and_unconfigured_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = str(Path(tmp) / "config.toml")
            env = {"HFM_CONFIG": cfg}
            # Default prod resolves to https://hf-mission.com
            self.assertEqual(config.active_profile_name(None, env), "prod")
            self.assertEqual(config.host_base(None, None, env), "https://hf-mission.com")

            # Unconfigured non-prod profile must refuse to fall back to prod
            with self.assertRaises(config.ConfigError):
                config.host_base("staging", None, env)

            # Save a custom named profile with explicit host
            config.save_profile("staging", {"api_key": "hfm_stage_key", "host": "http://127.0.0.1:9999"}, env=env)
            self.assertEqual(config.host_base("staging", None, env), "http://127.0.0.1:9999")
            self.assertEqual(config.hfm_api_base("staging", None, env), "http://127.0.0.1:9999/api/hfm/v1")
            self.assertEqual(config.resolve_token("staging", None, env), ("hfm_stage_key", "hfm_key"))
            self.assertEqual(config.active_profile_name(None, {**env, "HFM_PROFILE": "staging"}), "staging")

            # CLI `hfm auth profiles` lists profiles without leaking secrets
            env_backup = dict(os.environ)
            os.environ["HFM_CONFIG"] = cfg
            try:
                self.assertEqual(cli.main(["--json", "auth", "profiles"]), 0)
            finally:
                os.environ.clear()
                os.environ.update(env_backup)


class TestPreviewVisualizer(unittest.TestCase):
    def test_preview_opt_directory_and_archive_and_xss_escape(self):
        ex_dir = ROOT / "examples" / "clean-verify-sealed"
        html_out, payload = preview.build_preview_html(ex_dir)
        self.assertEqual(payload["mission"]["slug"], "clean-verify-regression-cpu")
        self.assertEqual(payload["mission"]["paradigm"], "opt")
        self.assertEqual(payload["source"]["kind"], "directory")
        self.assertEqual(payload["readiness"]["status"], "ready")
        self.assertTrue(payload["evidence"]["passed"])
        self.assertIn("<!DOCTYPE html>", html_out)
        self.assertIn("clean-verify-regression-cpu", html_out)
        # Must stay 100% offline with zero external CDN dependencies
        self.assertNotIn("fonts.googleapis.com", html_out)
        self.assertNotIn("unpkg.com", html_out)
        self.assertNotIn("jsdelivr.net", html_out)

        with tempfile.TemporaryDirectory() as tmp:
            arc = Path(tmp) / "sealed-test.mission"
            packer.pack_mission(ex_dir, out_path=arc, view="authoring")
            arc_html, arc_payload = preview.build_preview_html(arc)
            self.assertEqual(arc_payload["source"]["kind"], "archive")
            self.assertEqual(arc_payload["source"]["view"], "authoring")
            self.assertTrue(arc_payload["source"]["archive_sha256"])
            self.assertIn("clean-verify-regression-cpu", arc_html)

            # Verify CLI `hfm preview --no-serve --out` and `hfm mission preview --no-serve --out`
            out1 = Path(tmp) / "top.html"
            out2 = Path(tmp) / "sub.html"
            self.assertEqual(cli.main(["--json", "preview", str(arc), "--no-serve", "--out", str(out1)]), 0)
            self.assertEqual(cli.main(["--json", "mission", "preview", str(ex_dir), "--no-serve", "--out", str(out2)]), 0)
            self.assertTrue(out1.is_file() and out1.stat().st_size > 10_000)
            self.assertTrue(out2.is_file() and out2.stat().st_size > 10_000)

            # Script-breakout XSS escaping check
            d_xss = Path(tmp) / "xss-mission"
            scaffold.init_mission("xss-mission", d_xss, paradigm="opt", tag="math")
            (d_xss / "instruction.md").write_text("# Demo\n\n</script><img src=x onerror=alert(1)>\n", encoding="utf-8")
            xss_html, _ = preview.build_preview_html(d_xss)
            # Only the closing </script> of the template script blocks should appear — never unescaped inside JSON
            start_idx = xss_html.index('<script id="hfm-mission-data"')
            end_idx = xss_html.index("</script>", start_idx)
            embedded_json = xss_html[start_idx:end_idx]
            self.assertTrue("\\u003c/script" in embedded_json or "<\\/script" in embedded_json)
            self.assertNotIn("</script><img", embedded_json)

    def test_preview_milestone_and_localhost_server(self):
        import urllib.error
        import urllib.request

        with tempfile.TemporaryDirectory() as tmp:
            d_ms = Path(tmp) / "demo-ms-viz"
            scaffold.init_mission("demo-ms-viz", d_ms, paradigm="milestone", tag="math")
            (d_ms / "milestone" / "seed" / "routes.jsonl").write_text(
                '{"schema_version":"0.2","id":"r1","label":"Step","kind":"sufficient_reduction","target":"l1-root","polarity":"positive","premises":["l0-defs"],"bridge_state":"certified","discipline":"core"}\n',
                encoding="utf-8",
            )
            (d_ms / "milestone" / "seed" / "references.jsonl").write_text(
                '{"id":"ref1","authors":"A. Author","year":2025,"title":"Paper Title","venue":"J. Math"}\n',
                encoding="utf-8",
            )
            srv, url = preview.make_preview_server(d_ms, host="127.0.0.1", port=0)
            t = threading.Thread(target=srv.serve_forever, daemon=True)
            t.start()
            try:
                with urllib.request.urlopen(url, timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    self.assertIn("text/html", resp.headers.get("Content-Type", ""))
                    body = resp.read().decode("utf-8")
                    self.assertIn("demo-ms-viz", body)
                with urllib.request.urlopen(url + "api/mission.json", timeout=5) as resp:
                    self.assertEqual(resp.status, 200)
                    data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(data["live_reload"])
                    self.assertTrue(data["progress_map"]["present"])
                    self.assertEqual(data["progress_map"]["stats"]["total_nodes"], 2)
                    self.assertEqual(data["progress_map"]["stats"]["total_routes"], 1)
                    self.assertEqual(data["progress_map"]["stats"]["total_references"], 1)
                with urllib.request.urlopen(url + "healthz", timeout=5) as resp:
                    self.assertEqual(json.loads(resp.read().decode("utf-8")), {"ok": True})
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(url + "does-not-exist", timeout=5)
                self.assertEqual(ctx.exception.code, 404)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
