"""Configuration file for the Sphinx documentation builder.

For the full list of built-in configuration values, see the documentation:
https://www.sphinx-doc.org/en/master/usage/configuration.html
"""

from __future__ import annotations

import subprocess
import typing
from importlib.metadata import version as _version
from pathlib import Path

if typing.TYPE_CHECKING:
    from sphinx.application import Sphinx


def _last_commit_date(directory: Path) -> str | None:
    """Return the date of the last commit of the git repository.

    Parameters
    ----------
    directory : pathlib.Path
        Any directory inside the repository; git searches upwards from it.

    Returns
    -------
    str or None
        The committer date of ``HEAD`` as ``YYYY-MM-DD``, or ``None`` when it
        cannot be read: git is not installed, ``directory`` is not inside a
        repository, or the repository has no commits yet.
    """
    try:
        result = subprocess.run(
            ['git', 'log', '-1', '--format=%cs'],
            cwd=directory,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip() or None

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

project = 'MASAFI Sim Petri'
copyright = '2026, Jaume Figueras'
author = 'Jaume Figueras'

# Single source of truth: the installed distribution metadata, which setuptools
# fills in from ``pyproject.toml``. Building the docs therefore requires the
# package to be installed (``pip install -e ".[docs]"``).
release = _version('masafi-sim-petri')
version = '.'.join(release.split('.')[:2])

# ``|last_commit|`` is available on every page. The front page uses it to date
# the status of the net class still in progress. It is read from git at build
# time, so it never has to be updated by hand: the published docs are rebuilt
# on every push to main and always show the commit they were built from.
rst_epilog = f"""
.. |last_commit| replace:: {_last_commit_date(Path(__file__).parent) or 'unknown'}
"""

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.napoleon',
    'sphinx.ext.apidoc',
    'sphinx.ext.doctest',
    'sphinx.ext.intersphinx',
    'sphinx.ext.viewcode',
]

exclude_patterns = []

# -- API generation ----------------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/apidoc.html
#
# The ``api/`` stubs are regenerated on every build and are not tracked in git.

apidoc_modules = [
    {
        'path': '../../src/masafi_sim_petri',
        'destination': 'api',
        'separate_modules': True,
        'automodule_options': {'members', 'undoc-members', 'show-inheritance'},
    },
]

# -- intersphinx -------------------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/intersphinx.html
#
# Lets roles such as :exc:`ValueError` resolve to the standard library
# documentation. The inventory is fetched over the network and cached in the
# doctree directory; an offline build degrades to plain text with a warning
# rather than failing.

intersphinx_mapping = {
    'python': ('https://docs.python.org/3', None),
}

# -- autodoc -----------------------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html

autodoc_member_order = 'bysource'
# The package ``__init__`` files re-export the public API. Without
# 'ignore-module-all' autodoc follows their ``__all__`` and documents e.g.
# ``Place`` under both ``masafi_sim_petri`` and
# ``masafi_sim_petri.petri_net.place``, which Sphinx reports as a duplicate
# object description. Each class is documented once, in the module that
# defines it.
autodoc_default_options = {
    'ignore-module-all': True,
}
# Types stay in the rendered signature. NumPy-style docstrings already spell
# the types out in their ``Parameters`` section, so moving annotations into the
# description would render every parameter type twice.
autodoc_typehints = 'signature'


def _hide_generic_base(
    app: Sphinx | None,
    name: str,
    obj: object,
    options: object,
    bases: list[object],
) -> None:
    """Remove ``typing.Generic`` from the bases autodoc shows for a class.

    A class with type parameters, ``class MarkingTree[M]:``, inherits
    ``typing.Generic[M]`` without naming it, and autodoc would print
    "Bases: Generic" on its API page. The project never writes ``Generic``
    (see ``CLAUDE.md``), so every such base is the implicit one, and the page
    should not suggest otherwise. A subclass that fixes the parameter, such as
    ``MarkingTree[tuple[int, ...]]``, is left as it is, since that base says
    what the parameter is.

    Handler for the ``autodoc-process-bases`` event, connected in
    :func:`setup`.

    Parameters
    ----------
    app : sphinx.application.Sphinx or None
        The Sphinx application. Not used.
    name : str
        The fully qualified name of the class. Not used.
    obj : object
        The class being documented. Not used.
    options : object
        The autodoc options of the class. Not used.
    bases : list
        The bases autodoc is about to show. Changed in place: every
        ``Generic`` base is removed, and if nothing is left the list becomes
        ``[object]``, which is what any other class with no written base
        shows. An empty list would render as a bare "Bases:".
    """
    kept = [
        base
        for base in bases
        if base is not typing.Generic
        and typing.get_origin(base) is not typing.Generic
    ]
    bases[:] = kept or [object]

# -- napoleon ----------------------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/extensions/napoleon.html
#
# NumPy syntax only: Google-style parsing is off so that a malformed NumPy
# docstring fails loudly instead of being silently reinterpreted.

napoleon_numpy_docstring = True
napoleon_google_docstring = False
napoleon_include_init_with_doc = True
napoleon_use_rtype = True

# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'sphinx_rtd_theme'
# No ``html_static_path`` or ``templates_path``: the project has no custom
# static files or templates. git does not track empty directories, so pointing
# at an empty ``_static`` works locally but warns on a fresh checkout (CI).


# -- Event handlers ----------------------------------------------------------
# https://www.sphinx-doc.org/en/master/extdev/event_callbacks.html


def setup(app: Sphinx) -> None:
    """Connect the event handlers defined in this file.

    Sphinx calls a ``setup`` function found in ``conf.py`` as it does for an
    extension.

    Parameters
    ----------
    app : sphinx.application.Sphinx
        The Sphinx application.
    """
    app.connect('autodoc-process-bases', _hide_generic_base)
