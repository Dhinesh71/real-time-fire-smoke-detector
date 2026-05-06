@echo off
setlocal
title BACKEND

set "ROOT=%~dp0"
if exist "C:\Program Files\nodejs\npm.cmd" set "PATH=C:\Program Files\nodejs;%PATH%"

cd /d "%ROOT%backend"
call npm.cmd start
