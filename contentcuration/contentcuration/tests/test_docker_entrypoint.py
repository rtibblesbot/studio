import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from django.test import SimpleTestCase

ENTRYPOINT = Path(__file__).resolve().parents[3] / "docker/studio-dev/entrypoint.sh"

RECORD = '#!/bin/sh\necho "$(basename "$0") $*" >> "$CALLS"\n'
ADMIN_MISSING = 'case "$2" in shell) exit 1;; esac\n'


class DockerEntrypointTestCase(SimpleTestCase):
    def run_entrypoint(self, python="", uv=""):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            calls = root / "calls"
            for name, body in (("python", python), ("uv", uv), ("pnpm", "")):
                stub = root / name
                stub.write_text(RECORD + body)
                stub.chmod(0o755)
            process = subprocess.Popen(
                ["sh", str(ENTRYPOINT), "sh", "-c", "echo $$"],
                cwd=root,
                env={
                    **os.environ,
                    "PATH": f"{root}:{os.environ['PATH']}",
                    "CALLS": str(calls),
                },
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            stdout, _ = process.communicate(timeout=10)
            commands = [
                " ".join(line.split()[:3]) for line in calls.read_text().splitlines()
            ]
            return process, stdout.strip(), commands, calls.read_text().splitlines()

    def test_first_start_runs_setup(self):
        process, stdout, commands, _ = self.run_entrypoint(python=ADMIN_MISSING)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(
            commands,
            [
                "uv pip sync",
                "pnpm install --frozen-lockfile",
                "python contentcuration/manage.py migrate",
                "python contentcuration/manage.py loadconstants",
                "python contentcuration/manage.py shell",
                "python contentcuration/manage.py setup",
            ],
        )

    def test_later_start_migrates_without_setup(self):
        process, stdout, commands, _ = self.run_entrypoint()
        self.assertEqual(process.returncode, 0)
        self.assertIn("python contentcuration/manage.py migrate", commands)
        self.assertNotIn("python contentcuration/manage.py setup", commands)

    def test_command_replaces_the_entrypoint(self):
        process, stdout, commands, _ = self.run_entrypoint()
        self.assertEqual(stdout, str(process.pid))

    def test_requirements_missing_from_cache_install_online(self):
        process, stdout, commands, calls = self.run_entrypoint(
            uv='case "$*" in *--offline*) exit 1;; esac\n'
        )
        self.assertEqual(process.returncode, 0)
        self.assertEqual(
            calls[:2],
            [
                "uv pip sync --offline requirements.txt requirements-dev.txt",
                "uv pip sync requirements.txt requirements-dev.txt",
            ],
        )

    def test_setup_failure_prevents_startup(self):
        process, stdout, commands, _ = self.run_entrypoint(
            python=ADMIN_MISSING + 'case "$2" in setup) exit 1;; esac\n'
        )
        self.assertNotEqual(process.returncode, 0)
        self.assertEqual(commands[-1], "python contentcuration/manage.py setup")
        self.assertEqual(stdout, "")
