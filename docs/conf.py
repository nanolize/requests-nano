# Sphinx configuration of the Requests documentation.
import os
import sys

# The package and the Pygments style of the theme are imported from here.
sys.path.insert(0, os.path.abspath(".."))
sys.path.insert(0, os.path.abspath("_themes"))

import requests

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.intersphinx",
    "sphinx.ext.todo",
    "sphinx.ext.viewcode",
]
templates_path = ["_templates"]
source_suffix = ".rst"
root_doc = "index"

project = "Requests"
copyright = "Kenneth Reitz and contributors"
author = "Kenneth Reitz"
version = release = requests.__version__

language = None
exclude_patterns = ["_build"]
add_function_parentheses = False
add_module_names = True
pygments_style = "flask_theme_support.FlaskyStyle"
todo_include_todos = True

html_theme = "alabaster"
html_theme_options = {
    "show_powered_by": False,
    "github_user": "psf",
    "github_repo": "requests",
    "github_banner": True,
    "show_related": False,
    "note_bg": "#FFF59C",
}
html_static_path = ["_static"]
html_use_smartypants = False
html_sidebars = {
    "index": ["sidebar.html", "sourcelink.html", "searchbox.html"],
    "**": [
        "sidebar.html",
        "localtoc.html",
        "relations.html",
        "sourcelink.html",
        "searchbox.html",
    ],
}
html_show_sourcelink = False
html_show_sphinx = False
html_show_copyright = True
htmlhelp_basename = "Requestsdoc"

latex_elements = {}
latex_documents = [
    (root_doc, "Requests.tex", "Requests Documentation", author, "manual")
]
man_pages = [(root_doc, "requests", "Requests Documentation", [author], 1)]
texinfo_documents = [
    (
        root_doc,
        "Requests",
        "Requests Documentation",
        author,
        "Requests",
        "One line description of project.",
        "Miscellaneous",
    )
]

epub_title = project
epub_author = epub_publisher = author
epub_copyright = copyright
epub_exclude_files = ["search.html"]

intersphinx_mapping = {
    "python": ("https://docs.python.org/3/", None),
    "urllib3": ("https://urllib3.readthedocs.io/en/latest", None),
}
