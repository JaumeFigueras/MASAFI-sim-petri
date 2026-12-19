"""Tests for the root ``Makefile``.

The targets are run as ``make -n``, which prints the commands a target would
run and runs none of them, so nothing is built.
"""

import subprocess
from pathlib import Path

REPOSITORY = Path(__file__).resolve().parent.parent


def _dry_run(target: str) -> str:
    """Return the commands a target would run.

    Parameters
    ----------
    target : str
        The name of the target.

    Returns
    -------
    str
        What ``make -n`` printed: the commands of the target and of the
        ``make`` it calls in ``docs/``.
    """
    result = subprocess.run(
        ['make', '-n', target],
        cwd=REPOSITORY,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_docs_builds_only_what_changed() -> None:
    """``make docs`` is incremental: pages already built are reused.

    Sphinx keeps the pages it has read in ``docs/build/doctrees`` and reads
    again only those whose source changed. Nothing asks it to start over.
    """
    assert '-E' not in _dry_run('docs').split()


def test_docs_full_builds_every_page_again() -> None:
    """``make docs-full`` starts over: Sphinx's ``-E`` drops what it kept.

    An incremental build can miss a page. ``make doctest`` shares
    ``docs/build/doctrees`` with ``make docs``, so after it has read a
    changed docstring, ``make docs`` takes the page as up to date. A full
    build reads and writes every page, and shows every warning.
    """
    commands = _dry_run('docs-full')

    assert 'sphinx' in commands
    assert '-E' in commands.split()
