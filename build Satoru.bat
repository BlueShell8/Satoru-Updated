@echo off
:choice
set /P c=Do you want to freeze the exe with -UPX? [Y/N]?
if /I "%c%" EQU "Y" goto :freezewithupx
if /I "%c%" EQU "N" goto :freezewithoutupx
goto :choice

:freezewithoutupx
py -3.5 Windows_build.py 
goto:pause

:freezewithupx
py -3.5 Windows_build.py -upx
goto:pause

:pause
pause