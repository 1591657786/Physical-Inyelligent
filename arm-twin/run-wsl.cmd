@echo off
setlocal
pushd "%~dp0"
wsl.exe -d Ubuntu-24.04 -- bash ./run.sh %*
set "rc=%errorlevel%"
popd
if "%~1"=="" pause
exit /b %rc%
