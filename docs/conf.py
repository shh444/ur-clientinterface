from __future__ import annotations

import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.abspath('..'))

project = 'UR Client Interface Partner Guide'
author = 'Project Maintainer'
copyright = f"{datetime.now():%Y}, {author}"
release = 'v10'
version = 'v10'

extensions = [
    'sphinx.ext.autodoc',
    'sphinx.ext.autosummary',
    'sphinx.ext.napoleon',
    'sphinx.ext.viewcode',
    'sphinx_copybutton',
    'sphinx_design',
]

autosummary_generate = True
autodoc_member_order = 'bysource'
napoleon_google_docstring = True
napoleon_numpy_docstring = True

# Keep API docs focused on the practical public surface.
autodoc_default_options = {
    'members': True,
    'undoc-members': False,
    'show-inheritance': False,
}

templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']
root_doc = 'index'
language = 'en'

html_theme = 'pydata_sphinx_theme'
html_title = 'UR Client Interface Partner Guide'
html_static_path = ['_static']
html_css_files = ['custom.css']
html_last_updated_fmt = '%Y-%m-%d'
html_theme_options = {
    'navigation_with_keys': False,
    'show_toc_level': 2,
    'header_links_before_dropdown': 6,
    'navbar_align': 'left',
    'navbar_start': ['navbar-logo'],
    'navbar_center': ['navbar-nav'],
    'navbar_end': ['theme-switcher', 'navbar-icon-links'],
    'secondary_sidebar_items': ['page-toc'],
    'icon_links': [
        {
            'name': 'GitHub',
            'url': 'https://github.com/<your-org>/<your-repo>',
            'icon': 'fa-brands fa-github',
            'type': 'fontawesome',
        }
    ],
}
html_sidebars = {
    '**': ['sidebar-nav-bs', 'page-toc'],
}
