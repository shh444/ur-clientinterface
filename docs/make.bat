@ECHO OFF

pushd %~dp0

if "%PYTHON%" == "" (
    set PYTHON=python
)

%PYTHON% -c "import sphinx" >NUL 2>NUL
if errorlevel 1 (
    ECHO.
    ECHO Sphinx is not installed in this virtual environment.
    ECHO Run:
    ECHO   python -m pip install -r requirements.txt
    ECHO.
    popd
    exit /b 1
)

set SOURCEDIR=.
set BUILDDIR=_build

if "%1" == "" goto help

%PYTHON% -m sphinx -M %1 %SOURCEDIR% %BUILDDIR%
goto end

:help
ECHO.
ECHO Usage: make.bat ^<target^>
ECHO.
ECHO Example:
ECHO   python -m pip install -r requirements.txt
ECHO   .\make.bat html
ECHO.
ECHO Common targets:
ECHO   html      build standalone HTML files
ECHO   clean     remove the build directory
ECHO.

:end
popd
