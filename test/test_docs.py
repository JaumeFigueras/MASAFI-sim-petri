"""Tests for the helpers in the Sphinx configuration, ``docs/source/conf.py``.

``conf.py`` is not part of the package, so it is loaded from its path rather
than imported by name. Loading it runs it, exactly as Sphinx does.
"""

import importlib.util
import re
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

REPOSITORY = Path(__file__).resolve().parent.parent
CONF_PY = REPOSITORY / "docs" / "source" / "conf.py"


@pytest.fixture(scope="module")
def conf() -> ModuleType:
    """Load ``docs/source/conf.py`` as a module.

    Returns
    -------
    types.ModuleType
        The executed configuration module.
    """
    spec = importlib.util.spec_from_file_location("docs_conf", CONF_PY)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestLastCommitDate:
    """``_last_commit_date`` reads the date of ``HEAD`` from git."""

    def test_is_the_committer_date_of_head(self, conf: ModuleType) -> None:
        """Inside the repository it gives the date of the last commit."""
        head = subprocess.run(
            ["git", "show", "-s", "--format=%cd", "--date=short", "HEAD"],
            cwd=REPOSITORY,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
        assert conf._last_commit_date(REPOSITORY) == head

    def test_is_an_iso_date(self, conf: ModuleType) -> None:
        """The date has the ``YYYY-MM-DD`` form shown on the front page."""
        date = conf._last_commit_date(REPOSITORY)
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", date)

    def test_is_none_outside_a_repository(
        self,
        conf: ModuleType,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """A directory that is not in a repository gives ``None``.

        ``GIT_CEILING_DIRECTORIES`` stops git from searching above
        ``tmp_path``, in case the temporary directory sits inside some other
        repository.
        """
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
        assert conf._last_commit_date(tmp_path) is None

    def test_is_none_in_a_repository_without_commits(
        self,
        conf: ModuleType,
        tmp_path: Path,
    ) -> None:
        """A freshly initialised repository has no ``HEAD`` to date."""
        subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
        assert conf._last_commit_date(tmp_path) is None

    def test_is_none_without_git(
        self,
        conf: ModuleType,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """When the ``git`` executable cannot be found the result is ``None``."""
        monkeypatch.setenv("PATH", "")
        assert conf._last_commit_date(REPOSITORY) is None


def test_last_commit_substitution_holds_the_date(conf: ModuleType) -> None:
    """``|last_commit|`` is defined for every page with the date of ``HEAD``."""
    date = conf._last_commit_date(REPOSITORY)
    assert f".. |last_commit| replace:: {date}" in conf.rst_epilog


class Box[T]:
    """A class with a type parameter, as the analysis package writes them."""


class IntBox(Box[int]):
    """A subclass that fixes the type parameter."""


class NamedBox[T](str):
    """A class with a type parameter and an explicit base."""


class TestHideGenericBase:
    """``_hide_generic_base`` drops the base Python adds for type parameters.

    A class written ``class Box[T]:`` inherits ``typing.Generic[T]`` without
    naming it, and autodoc would show it on the API page as "Bases: Generic".
    The project never writes ``Generic`` itself, so the page should not
    suggest it does.
    """

    def test_a_class_with_type_parameters_shows_object(
        self, conf: ModuleType
    ) -> None:
        """With nothing else to show, the base is ``object``, as for any class.

        An empty list would render as a bare "Bases:".
        """
        bases = list(Box.__orig_bases__)
        conf._hide_generic_base(None, "Box", Box, None, bases)
        assert bases == [object]

    def test_an_explicit_base_is_kept(self, conf: ModuleType) -> None:
        """Only the added ``Generic`` goes; the base that was written stays."""
        bases = list(NamedBox.__orig_bases__)
        conf._hide_generic_base(None, "NamedBox", NamedBox, None, bases)
        assert bases == [str]

    def test_a_subclass_of_a_generic_class_is_untouched(
        self, conf: ModuleType
    ) -> None:
        """``IntBox`` shows ``Box[int]``, which says what the parameter is."""
        bases = list(IntBox.__orig_bases__)
        conf._hide_generic_base(None, "IntBox", IntBox, None, bases)
        assert bases == [Box[int]]

    def test_a_plain_class_is_untouched(self, conf: ModuleType) -> None:
        """A class without type parameters keeps the bases it has."""
        bases = [ValueError]
        conf._hide_generic_base(None, "Error", ValueError, None, bases)
        assert bases == [ValueError]

    def test_is_connected_to_autodoc(self, conf: ModuleType) -> None:
        """Sphinx calls ``setup`` from ``conf.py``, which connects the hook."""

        class RecordingApp:
            """Stands in for the Sphinx application, recording ``connect``."""

            def __init__(self) -> None:
                self.connected: list[tuple[str, object]] = []

            def connect(self, event: str, callback: object) -> None:
                """Record the event and the callback."""
                self.connected.append((event, callback))

        app = RecordingApp()
        conf.setup(app)
        assert app.connected == [
            ("autodoc-process-bases", conf._hide_generic_base)
        ]
