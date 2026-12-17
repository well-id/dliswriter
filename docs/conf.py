# Configuration file for the Sphinx documentation builder.
#
# For the full list of built-in configuration values, see the documentation:
# https://www.sphinx-doc.org/en/master/usage/configuration.html

# -- Project information -----------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#project-information

import re
from pathlib import Path

project = 'dliswriter'
copyright = '2023-2027, Well ID'
author = 'Dominika Dlugosz, Magne Lauritzen, Kamil Grunwald'

# Single source of truth for the version: src/dliswriter/__init__.py, which pyproject.toml also reads
# through [tool.hatch.version]. The file is parsed rather than imported, so building the docs does not
# require the package or its dependencies to be installed.
_version_file = Path(__file__).resolve().parent.parent / 'src' / 'dliswriter' / '__init__.py'
_version_match = re.search(r"^__version__\s*=\s*['\"]([^'\"]+)['\"]",
                           _version_file.read_text(encoding='utf-8'), re.MULTILINE)
if _version_match is None:
    raise RuntimeError(f'Could not find __version__ in {_version_file}')
release = _version_match.group(1)

# -- General configuration ---------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#general-configuration

extensions: list[str] = [
    'sphinxcontrib.mermaid'
]

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']


# -- Options for HTML output -------------------------------------------------
# https://www.sphinx-doc.org/en/master/usage/configuration.html#options-for-html-output

html_theme = 'classic'
html_static_path = ['_static']
html_logo = "../src/dliswriter/logo.png"

# Add an "Edit on GitHub" link to the top of all pages
html_context = {
    "display_github": True,
    "github_user": "well-id",
    "github_repo": "dliswriter",
    "github_version": "main",
    "conf_py_path": "/docs/",
}
