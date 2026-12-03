@echo off
rem ---------------------------------------------------------------------------
rem  Builds an aircraft manual: its website and its PDF, into output\<AIRCRAFT>\.
rem
rem  Double-click this file and type the aircraft when asked, or run it from a
rem  terminal in this folder:
rem      build.bat                 asks which manual to build
rem      build.bat F4F4            builds the F4F4 manual
rem      build.bat all             builds every manual
rem      build.bat F4F4 strict     stops on any warning (the same checks GitHub runs)
rem
rem  The manuals are the folders in manuals\ that contain a mkdocs.yml.
rem  It never commits or pushes anything: do that yourself in SourceTree.
rem ---------------------------------------------------------------------------
setlocal
cd /d "%~dp0"
set "PYTHONIOENCODING=utf-8"
set "STRICT="
set "MANUAL="
set "DONE="
set "FAILED="

:read_args
if "%~1"=="" goto args_done
if /i "%~1"=="strict" (set "STRICT=--strict") else (set "MANUAL=%~1")
shift
goto read_args
:args_done

rem Python: the project's virtual environment if there is one, otherwise the one on PATH.
set "PY=python"
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"

rem The available manuals.
set "LIST="
for /d %%D in (manuals\*) do if exist "%%D\mkdocs.yml" call :add_to_list "%%~nxD"
if not defined LIST (
    echo No manuals found: expected folders like manuals\F4F4\ with a mkdocs.yml inside.
    set "FAILED=none"
    goto end
)

:ask
if defined MANUAL goto check
echo.
echo Available manuals:%LIST%
set /p "MANUAL=Which manual do you want to build? Type its name, or ALL: "
goto ask

:check
if /i "%MANUAL%"=="all" goto build_all
set "FOUND="
for /d %%D in (manuals\*) do if /i "%%~nxD"=="%MANUAL%" if exist "%%D\mkdocs.yml" set "FOUND=%%~nxD"
if defined FOUND goto build_single
echo.
echo "%MANUAL%" is not one of the available manuals.
set "MANUAL="
goto ask

:build_single
call :build_one "%FOUND%"
goto summary

:build_all
for /d %%D in (manuals\*) do if exist "%%D\mkdocs.yml" call :build_one "%%~nxD"
goto summary

:summary
echo.
echo ===========================================================================
if defined DONE echo  Built:%DONE%
if defined DONE echo    Websites: output\^<AIRCRAFT^>\web_version\index.html
if defined DONE echo    PDFs:     output\^<AIRCRAFT^>\^<AIRCRAFT^>-handbook.pdf
if defined FAILED echo  FAILED:%FAILED%  - see the messages above.
echo  Nothing was committed: check your changes in SourceTree, then commit and push.
echo ===========================================================================
goto end

rem --- build one manual: %1 = its folder name in manuals\ --------------------
:build_one
echo.
echo ===== %~1 ===================================================================
echo [1/2] Website: output\%~1\web_version\
echo.
%PY% -m mkdocs build -f "manuals\%~1\mkdocs.yml" %STRICT%
if errorlevel 1 goto build_one_site_failed
echo.
echo [2/2] PDF: output\%~1\
echo.
%PY% tools\pdf\build_pdf.py --manual "%~1" %STRICT%
if errorlevel 1 goto build_one_pdf_failed
set "DONE=%DONE% %~1"
goto :eof
:build_one_site_failed
echo.
echo *** %~1: the website build failed, so its PDF was not built.
set "FAILED=%FAILED% %~1"
goto :eof
:build_one_pdf_failed
echo.
echo *** %~1: the PDF build failed. Its website was built.
set "FAILED=%FAILED% %~1"
goto :eof

:add_to_list
set "LIST=%LIST% %~1"
goto :eof

:end
echo.
pause
if defined FAILED (
    endlocal
    exit /b 1
)
endlocal
exit /b 0
