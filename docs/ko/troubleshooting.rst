문제 해결
=========

.. raw:: html

   <div class="lang-switch">
     <a class="lang-button" href="../en/troubleshooting.html">English</a>
     <a class="lang-button active" href="../ko/troubleshooting.html">한국어</a>
   </div>

연결은 되는데 필드가 안 보이는 경우
----------------------------------

실제 패킷이 하나 이상 들어와야 available field 목록이 채워집니다.
잠시 기다린 뒤 다시 확인하세요.

로봇에는 에러가 떴는데 GUI에서 코드가 안 보이는 경우
----------------------------------------------------

먼저 **Primary** 또는 **Primary Read-Only** 로 연결해 보세요.
그래도 안 보이면 **Export Debug Bundle** 을 사용하세요.
일부 이벤트는 구조화된 code 필드 대신 raw packet 텍스트로만 남을 수 있습니다.

왜 어떤 메시지는 code 가 ``null`` 또는 ``0`` 인가요?
----------------------------------------------------

모든 robot message 가 숫자 code 를 갖는 것은 아닙니다.
메시지 종류에 따라 code 가 없을 수 있고, 상태 전이 알림에서는 ``0`` 이 정상일 수 있습니다.

Windows 에서 ``'sphinx-build' is not recognized`` 에러가 나는 경우
------------------------------------------------------------------

현재 가상환경에 Sphinx 가 설치되지 않은 경우가 많습니다.
아래 명령으로 설치한 뒤 다시 빌드하세요.

.. code-block:: powershell

   python -m pip install -r docs\requirements.txt
   cd docs
   .\make.bat html

이미 ``docs`` 폴더 안에 있다면:

.. code-block:: powershell

   python -m pip install -r requirements.txt
   .\make.bat html

예전 DB/스키마와 충돌하는 경우
------------------------------

새 버전을 테스트할 때는 새 폴더에서 시작하고 ``runtime/`` 도 새로 생성하게 두는 것이 안전합니다.
기존 SQLite 파일과 충돌을 줄일 수 있습니다.
