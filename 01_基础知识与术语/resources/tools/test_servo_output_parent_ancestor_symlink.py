#!/usr/bin/env python3
"""POSIX-only directory-ancestor symlink race and component-walk prototype."""
from __future__ import annotations

import errno
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import servo_motor_thermal_profile_bootstrap_precision as bootstrap_precision  # noqa: E402


def _dir_open_flags() -> int:
    return os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | os.O_NOFOLLOW


def _open_absolute_directory_without_symlink_components(path: Path) -> int:
    """Open each absolute path component relative to its pinned parent FD."""
    absolute = Path(path)
    if not absolute.is_absolute():
        raise ValueError("prototype requires an absolute directory path")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_DIRECTORY"):
        raise RuntimeError("O_NOFOLLOW and O_DIRECTORY are required")
    flags = _dir_open_flags()
    current_fd = os.open("/", flags)
    try:
        for component in absolute.parts[1:]:
            if component in {"", ".", "/"}:
                continue
            next_fd = os.open(component, flags, dir_fd=current_fd)
            closing_fd, current_fd = current_fd, None
            os.close(closing_fd)
            current_fd = next_fd
        result_fd, current_fd = current_fd, None
        return result_fd
    finally:
        if current_fd is not None:
            os.close(current_fd)


@unittest.skipUnless(
    os.name == "posix"
    and hasattr(os, "O_NOFOLLOW")
    and hasattr(os, "O_DIRECTORY")
    and os.open in getattr(os, "supports_dir_fd", set()),
    "requires POSIX openat-style dir_fd, O_NOFOLLOW, and O_DIRECTORY",
)
class OutputParentAncestorSymlinkTests(unittest.TestCase):
    def test_component_walk_opens_a_regular_ancestor_chain(self):
        with tempfile.TemporaryDirectory(prefix="servo-ancestor-walk-") as root:
            parent = Path(root) / "one" / "two" / "output"
            parent.mkdir(parents=True)
            fd = _open_absolute_directory_without_symlink_components(
                parent.resolve(strict=False)
            )
            try:
                info = os.fstat(fd)
                self.assertTrue(os.path.isdir(parent))
                path_info = os.stat(parent)
                self.assertEqual((info.st_dev, info.st_ino), (path_info.st_dev, path_info.st_ino))
            finally:
                os.close(fd)

    def test_component_walk_rejects_an_intermediate_symlink(self):
        with tempfile.TemporaryDirectory(prefix="servo-ancestor-link-") as root:
            workspace = Path(root)
            actual = workspace / "actual"
            actual.mkdir()
            alias = workspace / "alias"
            os.symlink(actual, alias, target_is_directory=True)
            path = alias / "child" / "output"
            with self.assertRaises(OSError):
                _open_absolute_directory_without_symlink_components(path)

    def test_component_walk_rejects_ancestor_replaced_with_symlink_after_resolution(self):
        with tempfile.TemporaryDirectory(prefix="servo-ancestor-swap-") as root:
            workspace = Path(root)
            ancestor = workspace / "ancestor"
            parent = ancestor / "output"
            parent.mkdir(parents=True)
            redirected = workspace / "redirected"
            (redirected / "output").mkdir(parents=True)
            displaced = workspace / "displaced-ancestor"
            resolved_parent = parent.resolve(strict=False)
            real_open = os.open
            state = {"swapped": False}

            def swap_before_component_open(path, flags, *args, **kwargs):
                if (
                    not state["swapped"]
                    and path == "ancestor"
                    and kwargs.get("dir_fd") is not None
                ):
                    os.rename(ancestor, displaced)
                    os.symlink(redirected, ancestor, target_is_directory=True)
                    state["swapped"] = True
                return real_open(path, flags, *args, **kwargs)

            with patch(
                "test_servo_output_parent_ancestor_symlink.os.open",
                side_effect=swap_before_component_open,
            ):
                with self.assertRaises(OSError):
                    _open_absolute_directory_without_symlink_components(resolved_parent)

            self.assertTrue(state["swapped"])
            self.assertTrue((displaced / "output").is_dir())
            self.assertTrue((redirected / "output").is_dir())

    def test_production_output_parent_component_walk_rejects_ancestor_symlink_swap(self):
        """The production writer must reject an ancestor replaced after path resolution."""
        with tempfile.TemporaryDirectory(prefix="servo-output-ancestor-race-") as root:
            workspace = Path(root)
            ancestor = workspace / "ancestor"
            original_parent = ancestor / "output"
            original_parent.mkdir(parents=True)
            output_path = original_parent / "result.json"
            previous = b"stable output in original directory\\n"
            output_path.write_bytes(previous)

            redirected = workspace / "redirected"
            redirected_parent = redirected / "output"
            redirected_parent.mkdir(parents=True)
            displaced = workspace / "displaced-ancestor"
            real_open = os.open
            state = {"swapped": False}

            def swap_ancestor_before_component_open(path, flags, *args, **kwargs):
                if (
                    not state["swapped"]
                    and path == "ancestor"
                    and kwargs.get("dir_fd") is not None
                ):
                    os.rename(ancestor, displaced)
                    os.symlink(redirected, ancestor, target_is_directory=True)
                    state["swapped"] = True
                return real_open(path, flags, *args, **kwargs)

            with patch(
                "servo_motor_thermal_profile_bootstrap_precision.os.open",
                side_effect=swap_ancestor_before_component_open,
            ):
                with self.assertRaises(OSError) as caught:
                    bootstrap_precision._write_output_atomic(
                        output_path, '{"status":"must-not-publish"}\\n'
                    )

            self.assertTrue(state["swapped"])
            self.assertIn(caught.exception.errno, (errno.ELOOP, errno.ENOTDIR))
            self.assertEqual(
                (displaced / "output" / "result.json").read_bytes(), previous
            )
            self.assertFalse((redirected_parent / "result.json").exists())
            self.assertEqual(
                list((displaced / "output").glob(".result.json.*.tmp")), []
            )
            self.assertEqual(
                list(redirected_parent.glob(".result.json.*.tmp")), []
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
