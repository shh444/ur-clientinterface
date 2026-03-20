Troubleshooting
===============

.. raw:: html

   <div class="lang-switch">
     <a class="lang-button active" href="../en/troubleshooting.html">English</a>
     <a class="lang-button" href="../ko/troubleshooting.html">한국어</a>
   </div>

The app connects but no fields appear
-------------------------------------

Wait until at least one packet arrives. The available field list is populated from actual received data.

The robot shows an error but the code is not visible in the GUI
---------------------------------------------------------------

Use **Primary** or **Primary Read-Only** first. If the code still does not appear, export a debug bundle.
Some controller events appear as raw packet text instead of a structured code field.

Why are some message codes ``null`` or ``0``?
---------------------------------------------

Not every robot message type carries a numeric code. Some message families legitimately have no code,
while others use ``0`` for normal or transitional state notifications.

``'sphinx-build' is not recognized`` on Windows
-----------------------------------------------

This usually means Sphinx is not installed in the current virtual environment.
Run the install command below and build again:

.. code-block:: powershell

   python -m pip install -r docs\requirements.txt
   cd docs
   .\make.bat html

If you are already inside ``docs``:

.. code-block:: powershell

   python -m pip install -r requirements.txt
   .\make.bat html

Old database/schema issues
--------------------------

If you are testing a new version of the project, use a fresh folder and let it create a new ``runtime/`` directory.
This avoids conflicts with older SQLite files.
