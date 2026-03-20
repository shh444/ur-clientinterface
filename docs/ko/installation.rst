설치
====

.. raw:: html

   <div class="lang-switch">
     <a class="lang-button" href="../en/installation.html">English</a>
     <a class="lang-button active" href="../ko/installation.html">한국어</a>
   </div>

요구 사항
---------

- Python 3.11 이상을 권장합니다.
- GUI는 표준 라이브러리 ``tkinter`` 를 사용합니다.
- ``ur_error_codes.sqlite3`` 파일은 ``app.py`` 와 ``ur_client.py`` 옆에 두어야 합니다.

앱 실행
-------

.. code-block:: powershell

   cd C:\YourFolder\ur_clientinterface_dual_v9_api_docs
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   python app.py

``sphinx-build`` 오류 해결
--------------------------

Windows 에서 ``'sphinx-build' is not recognized`` 가 나오면 현재 가상환경에 Sphinx 가 설치되지 않은 상태입니다.

.. code-block:: powershell

   cd docs
   python -m pip install -r requirements.txt

문서 빌드
---------

.. code-block:: powershell

   .\make.bat html

생성된 문서는 다음 경로에 저장됩니다.

.. code-block:: text

   docs\_build\html\index.html

GitHub Pages
------------

``.github/workflows/docs.yml`` 파일이 포함되어 있습니다.
GitHub Pages의 소스를 **GitHub Actions** 로 설정한 뒤 ``main`` 브랜치에 push 하면 자동으로 배포됩니다.
