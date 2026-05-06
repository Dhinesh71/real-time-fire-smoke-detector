@echo off
setlocal
title FRONTEND

set "ROOT=%~dp0"
if exist "C:\Program Files\nodejs\npm.cmd" set "PATH=C:\Program Files\nodejs;%PATH%"

cd /d "%ROOT%frontend"
call npm.cmd run dev
