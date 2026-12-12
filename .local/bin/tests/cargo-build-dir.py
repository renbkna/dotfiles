#!/usr/bin/env python3
"""`cargo-build-dir`'s seed, keep and clean sharing one store: `clean` must not delete what a
running seed is making, and must still delete leftovers once no seed runs; `keep` gives the next
seed the build of the worktree that landed, and `clean` spares that copy while its repository
lives.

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
import time
import unittest
from pathlib import Path

SCRIPT = Path(
    os.environ.get("CARGO_BUILD_DIR") or Path(__file__).resolve().parent.parent / "cargo-build-dir"
)
NEW_CHECKOUT = ["seed", "0" * 40, "HEAD", "1"]
TAG_FILE = "CACHEDIR.TAG"
TAG = "Signature: 8a477f597d28d172789f06886806bc55\n"
# A toolchain that compares a unit's sources by their contents, as the workspaces seeded on this
# machine pin one (byblos's rust-toolchain.toml).
CONTENT_CHECKING = "nightly-2026-11-26"
# Each value Cargo gives a unit at compile time that names the workspace's or the build's place.
PATHS_TEST = """
#[test]
fn compiled_for_this_place() {
    let workspace = std::env::var("EXPECTED_WORKSPACE").unwrap();
    let build_directory = std::env::var("EXPECTED_BUILD_DIRECTORY").unwrap();
    assert_eq!(env!("CARGO_MANIFEST_DIR"), workspace);
    assert_eq!(ws::manifest(), workspace);
    assert_eq!(vendored::manifest(), format!("{workspace}/vendored"));
    assert_eq!(env!("CARGO_BIN_EXE_ws"), format!("{workspace}/target/debug/ws"));
    assert_eq!(env!("CARGO_TARGET_TMPDIR"), format!("{build_directory}/tmp"));
}
"""
# The argv seed gives cp: cp -a --reflink=always SOURCE PARTIAL.
STAND_IN_CP = """#!/bin/sh
{cp} -a "$3" "$4" || exit
find "$4" -type d -exec touch -d @1 {{}} +
{prepare}
"{script}" clean > "$CLEAN_LOG" 2>&1
"""


class Sandbox(unittest.TestCase):
    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.home = self.root / "home"
        self.store = self.root / "store"
        cargo_home = self.root / "cargo"
        cargo_home.mkdir()
        # The user's keys that decide what Cargo finds fresh, which a nightly toolchain honours.
        (cargo_home / "config.toml").write_text(
            f'[build]\nbuild-dir = "{self.store}/{{workspace-path-hash}}"\n'
            'fingerprint = "content"\n\n[unstable]\nchecksum-freshness = true\n'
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

    def seed(self, worktree: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(SCRIPT), *NEW_CHECKOUT],
            cwd=worktree or self.worktree,
            env=self.env,
            capture_output=True,
            text=True,
            timeout=120,
        )


class SeedAndClean(Sandbox):
    def test_seed_does_not_inherit_the_previous_compiler_probe(self) -> None:
        self.stand_in_cp()
        source = self.build_directory(self.main)
        probe = source / ".rustc_info.json"
        failed = '{"outputs":{"1":{"success":false,"stderr":"Connection refused"}}}'
        probe.write_text(failed)
        seeded = self.seed()
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        self.assertFalse((self.target / probe.name).exists())
        self.assertEqual(probe.read_text(), failed)
        self.assertEqual((self.target / "debug" / "unit").read_text(), "unit\n")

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


class SeedsDependenciesOnly(Sandbox):
    """Real builds, by the toolchain that compares contents: with file times Cargo rebuilds a new
    checkout's own crates whatever the seed holds."""

    def setUp(self) -> None:
        super().setUp()
        self.stand_in_cp()
        self.env["RUSTUP_TOOLCHAIN"] = CONTENT_CHECKING
        (self.main / "src" / "lib.rs").write_text(
            'pub fn manifest() -> &\'static str { env!("CARGO_MANIFEST_DIR") }\n'
        )
        (self.main / "src" / "main.rs").write_text("fn main() {}\n")
        # A path dependency that is no member of the workspace (Image2TextArt's `third_party`).
        with (self.main / "Cargo.toml").open("a") as manifest:
            manifest.write(
                '\n[dependencies]\nvendored = { path = "vendored" }\n\n'
                '[workspace]\nexclude = ["vendored"]\n'
            )
        (self.main / "vendored" / "src").mkdir(parents=True)
        (self.main / "vendored" / "Cargo.toml").write_text(
            '[package]\nname = "vendored"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        (self.main / "vendored" / "src" / "lib.rs").write_text(
            'pub fn manifest() -> &\'static str { env!("CARGO_MANIFEST_DIR") }\n'
        )
        (self.main / "tests").mkdir()
        (self.main / "tests" / "paths.rs").write_text(PATHS_TEST)
        self.run_in(self.main, "git", "add", "Cargo.toml", "src", "tests", "vendored")
        self.run_in(self.main, "git", "commit", "-q", "-m", "a crate that reads its place")
        self.built = self.build_directory(self.main)
        shutil.rmtree(self.built)
        built_in_main = self.run_tests(self.main)
        self.assertEqual(built_in_main.returncode, 0, built_in_main.stdout + built_in_main.stderr)
        # A dependency's unit and a file a test left, as a real build directory holds them.
        (self.built / "debug" / "build" / "some-dependency" / "0123" / "out").mkdir(parents=True)
        (self.built / "tmp" / "left-by-a-test").write_text("")
        self.second = self.main / ".claude" / "worktrees" / "second"
        self.run_in(self.main, "git", "worktree", "add", "-q", str(self.second))

    def run_tests(self, workspace: Path) -> subprocess.CompletedProcess[str]:
        """The workspace's tests, told where Cargo says it and its build directory are."""
        expected = {
            "EXPECTED_WORKSPACE": str(workspace),
            "EXPECTED_BUILD_DIRECTORY": str(self.build_directory(workspace)),
        }
        return subprocess.run(
            ["cargo", "test", "--offline"],
            cwd=workspace,
            env=self.env | expected,
            capture_output=True,
            text=True,
            timeout=120,
        )

    def test_a_seeded_worktrees_own_crates_are_compiled_for_its_place(self) -> None:
        seeded = self.seed(self.second)
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        target = self.build_directory(self.second)
        self.assertTrue((target / "debug" / "build" / "some-dependency" / "0123").is_dir())
        self.assertFalse((target / "debug" / "incremental").exists())
        self.assertEqual(list((target / "tmp").iterdir()), [])
        tested = self.run_tests(self.second)
        self.assertEqual(tested.returncode, 0, tested.stdout + tested.stderr)

    def test_a_build_laid_out_another_way_is_not_seeded(self) -> None:
        (self.built / "debug" / ".fingerprint").mkdir()
        seeded = self.seed(self.second)
        self.assertIn("is not laid out as", seeded.stderr)
        target = self.build_directory(self.second)
        self.assertFalse(target.exists())
        self.assertFalse(target.with_name(f"{target.name}.seeding").exists())


class Keep(Sandbox):
    """The worktree made in setUp stands at main's commit, as one that has just landed does."""

    def setUp(self) -> None:
        super().setUp()
        self.stand_in_cp()
        self.built = self.build_directory(self.main)
        self.kept = self.built.with_name(f"{self.built.name}.kept")

    def build(self, directory: Path, unit: str) -> None:
        (directory / "debug").mkdir(parents=True)
        (directory / TAG_FILE).write_text(TAG)
        (directory / "debug" / "unit").write_text(unit)

    def keep(self, checkout: Path) -> subprocess.CompletedProcess[str]:
        # post-merge's one argument: whether the merge was a squash.
        return self.run_in(checkout, str(SCRIPT), "keep", "0")

    def leftovers(self) -> list[str]:
        return [
            path.name
            for path in self.kept.parent.iterdir()
            if path.name.startswith(f"{self.kept.name}.")
        ]

    def test_the_next_seed_takes_the_landed_build_and_main_keeps_its_own(self) -> None:
        self.build(self.target, "landed\n")
        self.keep(self.main)
        self.assertEqual((self.kept / "debug" / "unit").read_text(), "landed\n")
        self.assertEqual((self.built / "debug" / "unit").read_text(), "unit\n")
        self.assertEqual(self.leftovers(), [])
        second = self.main / ".claude" / "worktrees" / "second"
        self.run_in(self.main, "git", "worktree", "add", "-q", str(second))
        seeded = self.seed(second)
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        self.assertEqual((self.build_directory(second) / "debug" / "unit").read_text(), "landed\n")

    def test_a_later_landing_replaces_the_copy_kept_before(self) -> None:
        self.build(self.kept, "older\n")
        self.build(self.target, "landed\n")
        self.keep(self.main)
        self.assertEqual((self.kept / "debug" / "unit").read_text(), "landed\n")
        self.assertEqual(self.leftovers(), [])

    def test_a_merge_no_worktree_stands_at_keeps_nothing(self) -> None:
        self.build(self.target, "landed\n")
        self.run_in(self.main, "git", "commit", "-q", "--allow-empty", "-m", "pulled")
        self.keep(self.main)
        self.assertFalse(self.kept.exists())

    def test_a_detached_worktree_at_the_merged_commit_is_passed_over(self) -> None:
        self.build(self.target, "landed\n")
        scratch = self.root / "scratch"
        self.run_in(self.main, "git", "worktree", "add", "-q", "--detach", str(scratch))
        # Built last, so the newer of the two.
        self.build(self.build_directory(scratch), "scratch\n")
        self.keep(self.main)
        self.assertEqual((self.kept / "debug" / "unit").read_text(), "landed\n")

    def test_a_merge_inside_a_linked_worktree_keeps_nothing(self) -> None:
        self.build(self.target, "landed\n")
        self.keep(self.worktree)
        self.assertFalse(self.kept.exists())

    def test_a_workspace_below_the_root_is_kept_and_seeded_at_its_own_place(self) -> None:
        self.check_nested_workspace()

    def test_literal_pathspecs_during_landing_still_keep_and_seed_nested_workspaces(self) -> None:
        self.env["GIT_LITERAL_PATHSPECS"] = "1"
        self.check_nested_workspace()

    def check_nested_workspace(self) -> None:
        below = self.main / "tools" / "below"
        (below / "src").mkdir(parents=True)
        (below / "Cargo.toml").write_text(
            '[package]\nname = "below"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n'
        )
        (below / "src" / "lib.rs").write_text("")
        self.run_in(self.main, "git", "add", "tools")
        self.run_in(self.main, "git", "commit", "-q", "-m", "a crate below the root")
        landed = self.main / ".claude" / "worktrees" / "landed"
        self.run_in(self.main, "git", "worktree", "add", "-q", str(landed))
        self.build(self.build_directory(self.main / "tools" / "below"), "main's own\n")
        self.build(self.build_directory(landed / "tools" / "below"), "landed below\n")
        self.build(self.build_directory(landed), "landed at the root\n")
        self.keep(self.main)
        next_one = self.main / ".claude" / "worktrees" / "next"
        self.run_in(self.main, "git", "worktree", "add", "-q", str(next_one))
        seeded = self.seed(next_one)
        self.assertEqual(seeded.returncode, 0, seeded.stderr)
        self.assertEqual(
            (self.build_directory(next_one / "tools" / "below") / "debug" / "unit").read_text(),
            "landed below\n",
        )
        self.assertEqual(
            (self.build_directory(next_one) / "debug" / "unit").read_text(), "landed at the root\n"
        )

    def test_a_bare_repository_with_a_work_tree_set_is_left_alone(self) -> None:
        # The shape of a dotfiles repository: git lists it as bare, with no commit.
        bare = self.root / "bare.git"
        self.run_in(self.root, "git", "init", "-q", "--bare", str(bare))
        self.env |= {"GIT_DIR": str(bare), "GIT_WORK_TREE": str(self.home)}
        self.keep(self.home)
        self.assertEqual(self.seed(self.home).returncode, 0)
        self.assertFalse(self.kept.exists())

    def test_clean_spares_a_live_repositorys_kept_copy_and_deletes_a_gone_ones(self) -> None:
        gone = self.store / "zz" / "0123456789abcd.kept"
        # Past the hour an orphan is given, far inside the days an idle directory is.
        two_hours_ago = time.time() - 2 * 3600
        for directory in (self.kept, gone):
            self.build(directory, "landed\n")
            for idle in (directory, directory / "debug"):
                os.utime(idle, (two_hours_ago, two_hours_ago))
        cleaned = self.run_in(self.home, str(SCRIPT), "clean")
        self.assertTrue(self.kept.is_dir(), cleaned.stdout)
        self.assertFalse(gone.exists(), cleaned.stdout)

    def test_clean_deletes_untagged_orphans_and_spares_claude_hooks(self) -> None:
        hooks = self.home / ".claude" / "hooks"
        (hooks / "src").mkdir(parents=True)
        (hooks / "Cargo.toml").write_text(
            '[package]\nname = "hooks"\nversion = "0.1.0"\nedition = "2021"\n'
        )
        (hooks / "src" / "lib.rs").write_text("")
        hooks_bd = self.build_directory(hooks)
        (hooks_bd / "debug").mkdir(parents=True)
        (hooks_bd / ".rustc_info.json").write_text("{}")

        orphan_rustc = self.store / "aa" / "0123456789abcd"
        (orphan_rustc / "debug").mkdir(parents=True)
        (orphan_rustc / ".rustc_info.json").write_text("{}")

        orphan_cov = self.store / "bb" / "0123456789abcd"
        (orphan_cov / "llvm-cov-target" / "debug").mkdir(parents=True)

        two_hours_ago = time.time() - 2 * 3600
        for root in (hooks_bd, orphan_rustc, orphan_cov):
            for dirpath, _, _ in os.walk(root, topdown=False):
                os.utime(dirpath, (two_hours_ago, two_hours_ago))

        cleaned = self.run_in(self.home, str(SCRIPT), "clean")
        self.assertTrue(hooks_bd.is_dir(), cleaned.stdout)
        self.assertFalse(orphan_rustc.exists(), cleaned.stdout)
        self.assertFalse(orphan_cov.exists(), cleaned.stdout)

    def test_keep_works_without_cachedir_tag_and_strips_incremental(self) -> None:
        (self.target / "debug" / "incremental" / "crate-oldhash").mkdir(parents=True)
        (self.target / "debug" / "incremental" / "crate-oldhash" / "session").write_text("old")
        (self.target / "tmp").mkdir(parents=True)
        (self.target / "tmp" / "leftover").write_text("x")
        (self.target / ".rustc_info.json").write_text("{}")
        (self.target / "debug" / "unit").write_text("untagged\n")
        self.keep(self.main)
        self.assertEqual((self.kept / "debug" / "unit").read_text(), "untagged\n")
        self.assertFalse((self.kept / "debug" / "incremental").exists())
        self.assertFalse((self.kept / ".rustc_info.json").exists())
        self.assertTrue((self.target / ".rustc_info.json").exists())
        self.assertEqual(list((self.kept / "tmp").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
