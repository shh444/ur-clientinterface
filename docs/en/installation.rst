Installation
============

.. raw:: html

   <div class="lang-switch">
     <a class="lang-button active" href="../en/installation.html">English</a>
     <a class="lang-button" href="../ko/installation.html">한국어</a>
   </div>

Requirements
------------

- Python 3.11 or newer is recommended.
- The GUI uses the standard-library ``tkinter`` module.
- The bundled error database file must stay next to ``app.py`` and ``ur_client.py``.

Run the app
-----------

.. code-block:: powershell

   cd C:\YourFolder\ur_clientinterface_dual_v9_api_docs
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python app.py

Fix ``sphinx-build`` not found
------------------------------

If Windows shows ``'sphinx-build' is not recognized``, Sphinx is not installed in the current virtual environment.

.. code-block:: powershell

   cd docs
   python -m pip install -r requirements.txt

Build the documentation locally
-------------------------------

.. code-block:: powershell

   .\make.bat html

After the build, open:

.. code-block:: text

   docs\_build\html\index.html

GitHub Pages
------------

A workflow file is included at ``.github/workflows/docs.yml``.
Enable **GitHub Pages** with **GitHub Actions** as the source, then push to ``main``.
