@echo off
cd /d "%~dp0"
set IP=
set /p IP=Server IP (Enter = 127.0.0.1): 
if "%IP%"=="" set IP=127.0.0.1
NetGP_Client.exe %IP%
