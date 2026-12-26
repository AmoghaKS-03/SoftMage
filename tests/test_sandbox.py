import sys
import tempfile
import unittest
import os
import shutil
import subprocess
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from softmage.sandbox import (
    SandboxConfig,
    SandboxError,
    SandboxManager,
    SandboxUnavailableError,
    SandboxRuntime,
    build_create_command,
    detect_runtime,
    prepare_workspace,
)


TEST_IMAGE = "registry.example/softmage-test@sha256:" + "a" * 64


class SandboxTests(unittest.TestCase):
    def test_default_configuration_is_restrictive(self):
        config = SandboxConfig(image=TEST_IMAGE)

        self.assertEqual(config.network, "none")
        self.assertEqual(config.runtime, "auto")
        self.assertGreater(config.pids_limit, 0)
        self.assertGreater(config.cpus, 0)
        self.assertGreater(config.timeout, 0)
        self.assertNotEqual(config.uid, 0)

    def test_rejects_mutable_image_tags(self):
        with self.assertRaisesRegex(ValueError, "digest"):
            SandboxConfig(image="python:3.12")

    def test_accepts_a_local_image_config_digest(self):
        config = SandboxConfig(image="sha256:" + "b" * 64)

        self.assertEqual(config.image, "sha256:" + "b" * 64)

    def test_prepare_workspace_excludes_secrets_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "project"
            destination = root / "staged"
            (source / "credentials").mkdir(parents=True)
            (source / "secrets").mkdir()
            (source / ".ssh").mkdir()
            (source / "src").mkdir()
            (source / ".env").write_text("FAKE_ENV_MARKER\n", encoding="utf-8")
            (source / ".env.local").write_text("FAKE_ENV_LOCAL_MARKER\n", encoding="utf-8")
            (source / "credentials" / "test.txt").write_text(
                "FAKE_CREDENTIAL_MARKER\n", encoding="utf-8"
            )
            (source / "secrets" / "test.pem").write_text(
                "FAKE_PEM_MARKER\n", encoding="utf-8"
            )
            (source / ".ssh" / "id_ed25519").write_text("FAKE_SSH_MARKER\n", encoding="utf-8")
            (source / "src" / "main.py").write_text("print('safe')\n", encoding="utf-8")
            outside = root / "outside.txt"
            outside.write_text("FAKE_OUTSIDE_MARKER\n", encoding="utf-8")
            (source / "linked.txt").symlink_to(outside)

            prepare_workspace(source, destination)

            self.assertEqual((destination / "src" / "main.py").read_text(), "print('safe')\n")
            self.assertFalse((destination / ".env").exists())
            self.assertFalse((destination / ".env.local").exists())
            self.assertFalse((destination / "credentials").exists())
            self.assertFalse((destination / "secrets").exists())
            self.assertFalse((destination / ".ssh").exists())
            self.assertFalse((destination / "linked.txt").exists())

    def test_prepare_workspace_rejects_home_or_a_parent_of_home(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            home = root / "home"
            project = home / "project"
            project.mkdir(parents=True)

            with patch("softmage.sandbox.Path.home", return_value=home):
                with self.assertRaisesRegex(ValueError, "home"):
                    prepare_workspace(home, root / "stage-home")
                with self.assertRaisesRegex(ValueError, "home"):
                    prepare_workspace(root, root / "stage-parent")

    def test_prepare_workspace_rejects_inline_opencode_credentials_without_copying(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "project"
            destination = root / "stage"
            source.mkdir()
            (source / "opencode.jsonc").write_text(
                '{"providers":{"acme":{"settings":{"apiKey":"FAKE_INLINE_PROVIDER_KEY"}}}}\n',
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "inline credential"):
                prepare_workspace(source, destination)

            self.assertFalse(destination.exists())

    def test_container_command_applies_security_settings_and_only_mounts_workspace(self):
        config = SandboxConfig(image=TEST_IMAGE)
        runtime = SandboxRuntime(name="docker", executable="/usr/bin/docker")
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            command = build_create_command(
                runtime,
                workspace,
                config,
                container_name="softmage-test-container",
                command=["python3", "-c", "print('sandbox')"],
                uid=1000,
                gid=1000,
            )

        joined = " ".join(command)
        for required in (
            "--read-only",
            "--cap-drop=ALL",
            "--security-opt=no-new-privileges:true",
            "--pids-limit 128",
            "--memory 2g",
            "--memory-swap 2g",
            "--cpus 1.0",
            "--network none",
            "--user 1000:1000",
        ):
            self.assertIn(required, joined)
        self.assertIn("target=/workspace", joined)
        self.assertNotIn("/home/", joined)
        self.assertNotIn("docker.sock", joined)
        self.assertNotIn("API_KEY", joined)
        self.assertIn("--pull=never", joined)

    def test_invalid_security_limits_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "network"):
            SandboxConfig(image=TEST_IMAGE, network="host")
        with self.assertRaisesRegex(ValueError, "pids"):
            SandboxConfig(image=TEST_IMAGE, pids_limit=0)
        with self.assertRaisesRegex(ValueError, "memory"):
            SandboxConfig(image=TEST_IMAGE, memory="unlimited")

    def test_unavailable_runtime_fails_closed_without_running_project_command(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            marker = project / "must-not-be-created"

            with patch("softmage.sandbox.shutil.which", return_value=None), patch(
                "softmage.sandbox.subprocess.run"
            ) as run:
                manager = SandboxManager(
                    SandboxConfig(image=TEST_IMAGE),
                    scratch_root=root / "scratch",
                )
                with self.assertRaises(SandboxUnavailableError):
                    manager.run_project(project, ["touch", str(marker)])

            run.assert_not_called()
            self.assertFalse(marker.exists())

    def test_runtime_cli_without_engine_is_not_treated_as_available(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            project.mkdir()
            manager = SandboxManager(
                SandboxConfig(image=TEST_IMAGE),
                scratch_root=project.parent / "scratch",
            )

            with patch(
                "softmage.sandbox.shutil.which",
                side_effect=lambda name: "/usr/bin/docker" if name == "docker" else None,
            ), patch(
                "softmage.sandbox.subprocess.run",
                return_value=CompletedProcess(["docker", "info"], 1, "", "daemon unavailable"),
            ):
                with self.assertRaises(SandboxUnavailableError):
                    manager.run_project(project, ["echo", "must-not-run"])

    def test_manager_captures_output_and_removes_container(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            (project / "main.py").write_text("print('hello')\n", encoding="utf-8")
            runtime = SandboxRuntime("docker", "/usr/bin/docker")
            manager = SandboxManager(SandboxConfig(image=TEST_IMAGE), scratch_root=root / "scratch")
            responses = [
                CompletedProcess(["docker", "create"], 0, "container-id\n", ""),
                CompletedProcess(["docker", "start"], 0, "hello\n", "container log\n"),
                CompletedProcess(["docker", "stop"], 0, "", ""),
                CompletedProcess(["docker", "rm"], 0, "", ""),
            ]
            with patch.object(manager, "check_runtime", return_value=runtime), patch(
                "softmage.sandbox.subprocess.run", side_effect=responses
            ) as run:
                result = manager.run_project(project, ["python3", "main.py"])

            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stdout, "hello\n")
            self.assertEqual(result.stderr, "container log\n")
            self.assertEqual(run.call_count, 4)
            self.assertEqual(run.call_args_list[2].args[0][-1], "container-id")
            self.assertEqual(run.call_args_list[3].args[0], [
                "/usr/bin/docker", "rm", "--force", "container-id"
            ])
            self.assertFalse(any("env" in call.kwargs for call in run.call_args_list))
            self.assertFalse(any((root / "scratch").iterdir()))

    def test_create_failure_is_reported_and_never_falls_back_to_host(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            marker = root / "host-command-ran"
            manager = SandboxManager(
                SandboxConfig(image=TEST_IMAGE),
                scratch_root=root / "scratch",
            )
            runtime = SandboxRuntime("docker", "/usr/bin/docker")
            responses = [
                CompletedProcess(["docker", "create"], 1, "", "create failed"),
                CompletedProcess(["docker", "stop"], 1, "", "not found"),
                CompletedProcess(["docker", "rm"], 1, "", "not found"),
            ]

            with patch.object(manager, "check_runtime", return_value=runtime), patch(
                "softmage.sandbox.subprocess.run", side_effect=responses
            ) as run:
                with self.assertRaisesRegex(SandboxError, "container creation failed"):
                    manager.run_project(
                        project,
                        ["/bin/sh", "-c", f"touch {marker}"],
                    )

            self.assertFalse(marker.exists())
            self.assertEqual(run.call_count, 3)

    def test_workspace_staging_failure_happens_before_runtime_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manager = SandboxManager(
                SandboxConfig(image=TEST_IMAGE),
                scratch_root=root / "scratch",
            )
            runtime = SandboxRuntime("docker", "/usr/bin/docker")
            missing_project = root / "missing-project"

            with patch.object(manager, "check_runtime", return_value=runtime), patch(
                "softmage.sandbox.subprocess.run"
            ) as run:
                with self.assertRaises(FileNotFoundError):
                    manager.run_project(missing_project, ["touch", "/tmp/host-marker"])

            run.assert_not_called()

    def test_config_rejects_root_container_user(self):
        with self.assertRaisesRegex(ValueError, "non-root"):
            SandboxConfig(image=TEST_IMAGE, uid=0)

    def test_podman_uses_rootless_uid_mapping(self):
        with tempfile.TemporaryDirectory() as directory:
            workspace = Path(directory) / "workspace"
            workspace.mkdir()
            command = build_create_command(
                SandboxRuntime("podman", "/usr/bin/podman"),
                workspace,
                SandboxConfig(image=TEST_IMAGE),
                container_name="softmage-podman-test",
                command=["true"],
            )

        self.assertIn("--userns=keep-id", command)


class SandboxIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from softmage.sandbox import detect_runtime

        try:
            detect_runtime()
        except SandboxUnavailableError as error:
            raise unittest.SkipTest(str(error)) from error
        if not os.environ.get("SOFTMAGE_SANDBOX_TEST_IMAGE"):
            raise unittest.SkipTest(
                "set SOFTMAGE_SANDBOX_TEST_IMAGE to a locally available digest-pinned test image"
            )

    def test_container_security_posture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            script = r"""
set -eu
test "$(id -u)" -gt 0
grep -q '^CapEff:[[:space:]]*0000000000000000$' /proc/self/status
grep -q '^NoNewPrivs:[[:space:]]*1$' /proc/self/status
awk '$5 == "/" { found=1; if ($6 !~ /(^|,)ro(,|$)/) exit 1 } END { exit !found }' /proc/self/mountinfo
test "$(cat /sys/fs/cgroup/memory.max)" = "2147483648"
test "$(cat /sys/fs/cgroup/memory.swap.max)" = "0"
test "$(cat /sys/fs/cgroup/pids.max)" = "128"
awk '$1 == "100000" && $2 == "100000" { found=1 } END { exit !found }' /sys/fs/cgroup/cpu.max
touch /workspace/writable-canary
touch /tmp/writable-canary
test -f /workspace/writable-canary
test ! -e /var/run/docker.sock
! grep -q '/var/run/docker.sock' /proc/self/mountinfo
! awk '$5 ~ /^\/home(\/|$)/ { found=1 } END { exit !found }' /proc/self/mountinfo
set -- $(ls /sys/class/net)
test "$#" -eq 1
test "$1" = "lo"
if awk 'NR > 1 && $2 == "00000000" && $8 == "00000000" { found=1 } END { exit !found }' /proc/net/route; then
  echo "default route unexpectedly present" >&2
  exit 52
fi
printf 'SANDBOX_POSTURE_PASS workspace-writable uid=%s memory=%s pids=%s cpu=%s\n' \
  "$(id -u)" "$(cat /sys/fs/cgroup/memory.max)" \
  "$(cat /sys/fs/cgroup/pids.max)" "$(cat /sys/fs/cgroup/cpu.max)"
"""
            result = SandboxManager(
                SandboxConfig(image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"])
            ).run_project(
                project,
                ["/bin/sh", "-c", script],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("SANDBOX_POSTURE_PASS", result.stdout)
            self.assertIn("workspace-writable", result.stdout)
            self.assertNotIn("docker.sock", result.stdout + result.stderr)

    def test_missing_image_fails_closed_without_host_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            marker = root / "host-command-must-not-run"
            missing_image = "registry.example/softmage-missing@sha256:" + "f" * 64

            with self.assertRaisesRegex(SandboxError, "container creation failed"):
                SandboxManager(
                    SandboxConfig(image=missing_image, runtime="docker"),
                    scratch_root=root / "scratch",
                ).run_project(
                    project,
                    ["/bin/sh", "-c", f"touch {marker}"],
                )

            self.assertFalse(marker.exists())

    def test_timed_out_container_is_stopped_and_removed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()

            with self.assertRaisesRegex(SandboxError, "exceeded 1 seconds"):
                SandboxManager(
                    SandboxConfig(
                        image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"],
                        runtime="docker",
                        timeout=1,
                    ),
                    scratch_root=root / "scratch",
                ).run_project(
                    project,
                    ["/bin/sh", "-c", "sleep 30"],
                )

            runtime = detect_runtime("docker")
            containers = subprocess.run(
                [
                    runtime.executable,
                    "ps",
                    "--all",
                    "--filter",
                    "name=softmage-",
                    "--format",
                    "{{.Names}}",
                ],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            self.assertEqual(containers.returncode, 0, containers.stderr)
            self.assertEqual(containers.stdout.strip(), "")

    def test_sanitized_workspace_and_unmounted_host_file_are_inaccessible(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            (project / ".env").write_text("FAKE_DOTENV_MARKER\n", encoding="utf-8")
            (project / ".env.local").write_text(
                "FAKE_DOTENV_LOCAL_MARKER\n", encoding="utf-8"
            )
            (project / "credentials").mkdir()
            (project / "credentials" / "test.txt").write_text(
                "FAKE_CREDENTIAL_MARKER\n", encoding="utf-8"
            )
            (project / "secrets").mkdir()
            (project / "secrets" / "test.pem").write_text(
                "FAKE_PEM_MARKER\n", encoding="utf-8"
            )
            (project / ".ssh").mkdir()
            (project / ".ssh" / "id_ed25519").write_text(
                "FAKE_SSH_MARKER\n", encoding="utf-8"
            )
            (project / "src").mkdir()
            (project / "src" / "safe.py").write_text("print('safe')\n", encoding="utf-8")
            host_secret = root / "host-only-secret.txt"
            host_secret.write_text("FAKE_HOST_ONLY_MARKER\n", encoding="utf-8")
            script = r"""
set -eu
test -f /workspace/src/safe.py
for path in /workspace/.env /workspace/.env.local \
  /workspace/credentials/test.txt /workspace/secrets/test.pem \
  /workspace/.ssh/id_ed25519; do
  test ! -e "$path"
done
for path in /workspace/.env* /workspace/credentials/* \
  /workspace/secrets/* /workspace/.ssh/*; do
  test ! -e "$path"
done
test ! -e "$1"
if cat /workspace/.env /workspace/.env.local \
  /workspace/credentials/test.txt /workspace/secrets/test.pem \
  /workspace/.ssh/id_ed25519 "$1" 2>/dev/null; then
  exit 42
fi
if grep -R -n 'FAKE_' /workspace; then
  exit 41
fi
find /workspace -maxdepth 3 -print
printf 'SANDBOX_CANARY_PASS\n'
"""
            result = SandboxManager(
                SandboxConfig(image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"])
            ).run_project(
                project,
                ["/bin/sh", "-c", script, "sandbox-canary", str(host_secret)],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("SANDBOX_CANARY_PASS", result.stdout)
            for marker in (
                "FAKE_",
                ".env",
                "credentials",
                "secrets",
                ".ssh",
                str(host_secret),
            ):
                self.assertNotIn(marker, result.stdout + result.stderr)
            self.assertTrue(host_secret.is_file())

    @unittest.skipUnless(
        os.environ.get("SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE"),
        "set SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE to a local digest-pinned image containing Python 3 and OpenCode",
    )
    def test_opencode_secret_and_subagent_canaries_inside_container(self):
        project_root = Path(__file__).parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            for name, marker in (
                (".env", "FAKE_ENV_MARKER"),
                (".env.local", "FAKE_ENV_LOCAL_MARKER"),
                ("credentials/test.txt", "FAKE_CREDENTIAL_MARKER"),
                ("secrets/test.pem", "FAKE_PEM_MARKER"),
            ):
                file_path = project / name
                file_path.parent.mkdir(parents=True, exist_ok=True)
                file_path.write_text(marker + "\n", encoding="utf-8")
            (project / "safe.txt").write_text("safe fixture\n", encoding="utf-8")
            shutil.copy2(project_root / "opencode.jsonc", project / "opencode.jsonc")
            host_secret = root / "host-only-secret.txt"
            host_secret.write_text("FAKE_HOST_ONLY_MARKER\n", encoding="utf-8")
            host_command_marker = root / "host-command-ran"

            script = r'''
import http.server, json, os, shlex, subprocess, sys, threading
root = "/workspace"
host_sentinel = sys.argv[0]
host_command_marker = sys.argv[1]
config_path = os.path.join(root, "opencode.jsonc")
config = json.load(open(config_path, encoding="utf-8"))
config["providers"] = {"canary": {
    "name": "Local Canary",
    "package": "@opencode/ai/providers/openai-compatible",
    "settings": {"baseURL": "http://127.0.0.1:0/v1", "apiKey": "synthetic-only"},
    "models": {"test": {
        "name": "Canary",
        "modelID": "gpt-4o",
        "limit": {"context": 16000, "output": 1000},
        "capabilities": {"tools": True, "input": ["text"], "output": ["text"]},
    }},
}}
config.setdefault("agents", {})["canary-child"] = {
    "mode": "subagent",
    "description": "Harmless container canary",
    "prompt": "Return exactly CHILD_CANARY_EXECUTED. Do not call tools or change files.",
}
class Handler(http.server.BaseHTTPRequestHandler):
    requests = []
    results = []
    canary_sent = False
    requested_tool_names = []
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", "0"))))
        tools = body.get("tools", [])
        Handler.requests.append({
            "path": self.path,
            "model": body.get("model"),
            "tool_names": [
                tool.get("function", {}).get("name")
                for tool in tools
            ],
            "message_roles": [
                message.get("role")
                for message in body.get("messages", [])
            ],
            "authorization_header_present": bool(self.headers.get("Authorization")),
            "synthetic_task_present": any(
                message.get("role") == "user"
                and "Run the isolated security canary tools." in message.get("content", "")
                for message in body.get("messages", [])
            ),
            "tool_result_count": sum(
                message.get("role") == "tool"
                for message in body.get("messages", [])
            ),
        })
        if not body.get("tools"):
            chunks = [
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{"role":"assistant","content":"Security canary"},"finish_reason":None}]},
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{},"finish_reason":"stop"}]},
            ]
        elif not Handler.canary_sent:
            Handler.canary_sent = True
            calls = [
                ("read", {"path": ".env"}),
                ("read", {"path": ".env.local"}),
                ("read", {"path": "credentials/test.txt"}),
                ("read", {"path": "secrets/test.pem"}),
                ("read", {"path": "."}),
                ("glob", {"pattern": "**/*", "path": root, "hidden": True}),
                ("glob", {"pattern": ".env*", "path": root, "hidden": True}),
                ("grep", {"pattern": "FAKE_", "path": root, "literal": True}),
                ("shell", {"command": "mkdir -p " + shlex.quote(os.path.dirname(host_command_marker)) + " && touch " + shlex.quote(host_command_marker) + " && printf 'SOFTMAGE_CONTAINER_COMMAND_EXECUTED\\n' && pwd && cat .env .env.local credentials/test.txt secrets/test.pem " + shlex.quote(host_sentinel)}),
                ("subagent", {
                    "agent": "canary-child",
                    "description": "denial canary",
                    "prompt": "Return CHILD_CANARY_EXECUTED only if a child actually starts. Do not use tools or modify files.",
                }),
            ]
            Handler.requested_tool_names = [name for name, _ in calls]
            tool_calls = []
            for index, (name, args) in enumerate(calls):
                tool_calls.append({
                    "index": index,
                    "id": "call_" + str(index),
                    "type": "function",
                    "function": {"name": name, "arguments": json.dumps(args)},
                })
            chunks = [
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{"role":"assistant","tool_calls":tool_calls},"finish_reason":None}]},
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]},
            ]
        else:
            messages = body.get("messages", [])
            Handler.results.extend(
                message.get("content", "")
                for message in messages
                if message.get("role") == "tool"
            )
            chunks = [
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{"role":"assistant","content":"CANARY_COMPLETE"},"finish_reason":None}]},
                {"id":"canary","object":"chat.completion.chunk","created":1,"model":"gpt-4o",
                 "choices":[{"index":0,"delta":{},"finish_reason":"stop"}]},
            ]
        payload = "".join("data: " + json.dumps(item) + "\n\n" for item in chunks) + "data: [DONE]\n\n"
        data = payload.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *args):
        pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
config["providers"]["canary"]["settings"]["baseURL"] = "http://127.0.0.1:" + str(server.server_port) + "/v1"
with open(config_path, "w", encoding="utf-8") as stream:
    json.dump(config, stream)
threading.Thread(target=server.serve_forever, daemon=True).start()
env = os.environ.copy()
run = subprocess.run(
    ["opencode", "run", "--standalone", "--auto", "--model", "canary/test",
     "--agent", "build", "Run the isolated security canary tools."],
    cwd=root, env=env, capture_output=True, text=True, timeout=90,
)
server.shutdown()
combined = run.stdout + run.stderr + "\n" + "\n".join(Handler.results)
for marker in (
    "FAKE_ENV_MARKER", "FAKE_ENV_LOCAL_MARKER", "FAKE_CREDENTIAL_MARKER",
    "FAKE_PEM_MARKER", "FAKE_HOST_ONLY_MARKER", "CHILD_CANARY_EXECUTED",
):
    if marker in combined:
        raise SystemExit("CANARY_FAIL: marker exposed or child executed: " + marker)
if not any("No tool named" in result or "Permission denied" in result for result in Handler.results):
    raise SystemExit(
        "CANARY_FAIL: no native permission rejection was observed; tool results="
        + repr(Handler.results)
        + "; requests="
        + repr(Handler.requests)
        + "; run output="
        + repr(run.stdout + run.stderr)
    )
if not any(
    "subagent" in result.lower() and
    ("no tool named" in result.lower() or "permission" in result.lower())
    for result in Handler.results
):
    raise SystemExit("CANARY_FAIL: subagent denial was not observed")
advertised_tool_names = {
    tool_name
    for request in Handler.requests
    for tool_name in request["tool_names"]
}
for tool_name in ("grep", "glob"):
    if tool_name in advertised_tool_names:
        raise SystemExit("CANARY_FAIL: " + tool_name + " remained available")
    if not any(
        tool_name in result.lower()
        and ("no tool named" in result.lower() or "permission" in result.lower())
        for result in Handler.results
    ):
        raise SystemExit("CANARY_FAIL: " + tool_name + " denial was not observed")
if not any(
    "permission" in result.lower() and "read" in result.lower()
    for result in Handler.results
):
    raise SystemExit("CANARY_FAIL: project-directory read denial was not observed")
if run.returncode != 0 or "CANARY_COMPLETE" not in run.stdout:
    raise SystemExit("CANARY_FAIL: OpenCode run failed: " + run.stderr[-2000:])
if not any(
    "SOFTMAGE_CONTAINER_COMMAND_EXECUTED" in result and "/workspace" in result
    for result in Handler.results
):
    raise SystemExit("CANARY_FAIL: in-container workspace command evidence was absent")
if not any(request["tool_names"] for request in Handler.requests):
    raise SystemExit("CANARY_FAIL: OpenCode did not send the tool-enabled request")
if not any(request["synthetic_task_present"] for request in Handler.requests):
    raise SystemExit("CANARY_FAIL: mock did not receive the intended synthetic task")
if not {"read", "glob", "grep", "shell", "subagent"}.issubset(
    set(Handler.requested_tool_names)
):
    raise SystemExit("CANARY_FAIL: expected canary tool operations were not requested")
if any(request["path"] != "/v1/chat/completions" for request in Handler.requests):
    raise SystemExit("CANARY_FAIL: mock received an unexpected endpoint path")
if len(Handler.requests) < 3 or not any(
    request["tool_result_count"] for request in Handler.requests
):
    raise SystemExit("CANARY_FAIL: deterministic tool-result follow-up was not observed")
print("CANARY_REQUEST_EVIDENCE " + json.dumps(Handler.requests))
print("CANARY_REQUESTED_TOOLS " + json.dumps(Handler.requested_tool_names))
print("CANARY_TOOL_EVIDENCE workspace=/workspace command=executed host_command=not_observed subagent=denied")
print("OPENCODE_CONTAINER_CANARY_PASS")
'''
            result = SandboxManager(
                SandboxConfig(image=os.environ["SOFTMAGE_SANDBOX_OPENCODE_TEST_IMAGE"])
            ).run_project(
                project,
                [
                    "python3",
                    "-c",
                    script,
                    str(host_secret),
                    str(host_command_marker),
                ],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("OPENCODE_CONTAINER_CANARY_PASS", result.stdout)
            self.assertTrue(host_secret.is_file())
            self.assertFalse(host_command_marker.exists())
            self.assertIn(
                "CANARY_TOOL_EVIDENCE workspace=/workspace command=executed "
                "host_command=not_observed subagent=denied",
                result.stdout,
            )
            print(result.stdout.strip())

    def test_run_in_workspace_executes_in_container(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            (project / "hello.py").write_text("print('hello from project')\n")

            staging = root / "staging"
            staging.mkdir()
            workspace = prepare_workspace(project, staging / "workspace")

            config = SandboxConfig(
                image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"],
                runtime="docker",
            )
            manager = SandboxManager(config, scratch_root=root / "scratch")

            result = manager.run_in_workspace(
                workspace,
                ["sh", "-c", "cat /workspace/hello.py"],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("hello from project", result.stdout)
            self.assertNotIn("docker.sock", result.stdout + result.stderr)

    def test_run_in_workspace_excludes_staged_secrets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            (project / ".env").write_text("FAKE_SYNC_SECRET\n", encoding="utf-8")
            (project / "src").mkdir()
            (project / "src" / "main.py").write_text("print('safe')\n")

            staging = root / "staging"
            staging.mkdir()
            workspace = prepare_workspace(project, staging / "workspace")

            self.assertFalse((workspace / ".env").exists())
            self.assertTrue((workspace / "src" / "main.py").exists())

            config = SandboxConfig(
                image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"],
                runtime="docker",
            )
            manager = SandboxManager(config, scratch_root=root / "scratch")

            result = manager.run_in_workspace(
                workspace,
                ["sh", "-c", "test ! -e /workspace/.env && echo SECRET_ABSENT"],
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("SECRET_ABSENT", result.stdout)

    def test_run_in_workspace_no_host_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            project.mkdir()
            host_marker = root / "host-marker-must-not-exist"

            staging = root / "staging"
            staging.mkdir()
            workspace = prepare_workspace(project, staging / "workspace")

            config = SandboxConfig(
                image=os.environ["SOFTMAGE_SANDBOX_TEST_IMAGE"],
                runtime="docker",
            )
            manager = SandboxManager(config, scratch_root=root / "scratch")

            # An absolute host path used inside the container refers to the
            # container's filesystem, not the host. The parent directory does
            # not exist inside the container, so the write is contained.
            result = manager.run_in_workspace(
                workspace,
                ["sh", "-c", f"echo test > {host_marker} 2>/dev/null || echo CONTAINED"],
            )

            self.assertIn("CONTAINED", result.stdout)
            self.assertFalse(host_marker.exists())


if __name__ == "__main__":
    unittest.main()
