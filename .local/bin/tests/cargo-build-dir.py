#!/usr/bin/env python3
"""`cargo-build-dir`'s seed and clean sharing one store: `clean` must not delete what a running
seed is making, and must still delete leftovers once no seed runs.

Each test runs the real script in a sandbox: HOME, CARGO_HOME (with its own build-dir store) and
git's config all point under a temporary directory outside the user's home, so neither the user's
`~/.cargo/config.toml` nor the global post-checkout seed hook reaches it. A stand-in `cp`, first
on PATH, copies without reflink (the sandbox may be tmpfs), gives the partial copy the old mtimes
`cp -a` keeps from an idle source, and then runs `clean`, so `clean` runs while the seed is between
its copy and its rename, holding its locks. Run: `python3 -I ~/.local/bin/tests/cargo-build-dir.py`;
CARGO_BUILD_DIR names another copy of the script to test.
"""

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(
    os.environ.get("CARGO_BUILD_DIR") or Path(__file__).resolve().parent.parent / "cargo-build-dir"
)
NEW_CHECKOUT = ["seed", "0" * 40, "HEAD", "1"]
TAG_FILE = "CACHEDIR.TAG"
TAG = "Signature: 8a477f597d28d172789f06886806bc55\n"
# The argv seed gives cp: cp -a --reflink=always SOURCE PARTIAL.
STAND_IN_CP = """#!/bin/sh
{cp} -a "$3" "$4" || exit
find "$4" -type d -exec touch -d @1 {{}} +
{prepare}
"{script}" clean > "$CLEAN_LOG" 2>&1
"""


class SeedAndClean(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.home = self.root / "home"
        self.store = self.root / "store"
        cargo_home = self.root / "cargo"
        cargo_home.mkdir()
        (cargo_home / "config.toml").write_text(
            f'[build]\nbuild-dir = "{self.store}/{{workspace-path-hash}}"\n'
        )
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.clean_log = self.root / "clean.log"
        self.env = {
            "PATH": f"{self.bin}:{os.environ['PATH']}",
            "HOME": str(self.home),
            "CARGO_HOME": str(cargo_home),
            # rustup's own home stays the user's, which HOME no longer leads to.
            "RUSTUP_HOME": os.environ.get("RUSTUP_HOME") or str(Path.home() / ".rustup"),
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
            "CLEAN_LOG": str(self.clean_log),
        }
        self.main = self.home / "Projects" / "ws"
        (self.main / "src").mkdir(parents=True)
        (self.main / "Cargo.toml").write_text(
            '[package]\nname = "ws"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        (self.main / "src" / "lib.rs").write_text("")
        self.run_in(self.main, "git", "init", "-q", "-b", "main")
        self.run_in(self.main, "git", "add", "Cargo.toml", "src/lib.rs")
        self.run_in(self.main, "git", "commit", "-q", "-m", "init")
        self.worktree = self.main / ".claude" / "worktrees" / "wt"
        self.run_in(self.main, "git", "worktree", "add", "-q", str(self.worktree))
        source = self.build_directory(self.main)
        (source / "debug").mkdir(parents=True)
        (source / TAG_FILE).write_text(TAG)
        (source / "debug" / "unit").write_text("unit\n")
        self.target = self.build_directory(self.worktree)

    def run_in(self, cwd: Path, *argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            argv, cwd=cwd, env=self.env, capture_output=True, text=True, check=True, timeout=120
        )

    def build_directory(self, workspace: Path) -> Path:
        found = self.run_in(
            workspace, "cargo", "metadata", "--format-version", "1", "--no-deps", "--offline"
        )
        return Path(json.loads(found.stdout)["build_directory"])

    def stand_in_cp(self, prepare: str = "") -> None:
        cp = self.bin / "cp"
        cp.write_text(
            STAND_IN_CP.format(cp=shutil.which("cp"), prepare=prepare, script=SCRIPT)
        )
        cp.chmod(0o755)

    def seed(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), *NEW_CHECKOUT],
            cwd=self.worktree,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_clean_spares_the_partial_copy_of_a_running_seed(self) -> None:
        self.stand_in_cp()
        seeded = self.seed()
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        self.assertNotIn(".seeding (no workspace", self.clean_log.read_text())
        self.assertEqual((self.target / "debug" / "unit").read_text(), "unit\n")
        self.assertFalse(self.target.with_name(f"{self.target.name}.seeding").exists())

    def test_clean_spares_a_prefix_another_seed_just_made(self) -> None:
        # Another seed's prefix, made and not yet locked or filled.
        other = self.store / "zz"
        self.stand_in_cp(prepare=f'mkdir -p "{other}"')
        seeded = self.seed()
        self.assertTrue(other.is_dir(), self.clean_log.read_text())
        self.assertEqual(seeded.returncode, 0, seeded.stderr)

    def test_clean_deletes_a_killed_seeds_leftovers_once_no_seed_runs(self) -> None:
        partial = self.target.with_name(f"{self.target.name}.seeding")
        (partial / "debug").mkdir(parents=True)
        (partial / TAG_FILE).write_text(TAG)
        for directory in (partial, partial / "debug"):
            os.utime(directory, (1, 1))
        empty = self.store / "zz"
        empty.mkdir()
        cleaned = self.run_in(self.home, str(SCRIPT), "clean")
        self.assertFalse(partial.exists(), cleaned.stdout)
        self.assertFalse(empty.exists(), cleaned.stdout)
        self.assertTrue(self.build_directory(self.main).is_dir(), "the live source stays")


if __name__ == "__main__":
    unittest.main()
