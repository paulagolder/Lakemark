@echo off
rem Install LakeMark on this Windows computer, from the USB stick: double-click this file.
rem
rem Makes Documents\LakeMark, laid out like the LakeMark folder on the stick:
rem
rem     lakemark.exe     the program
rem     README.txt       how it works (and the sign that the data is in this folder)
rem     properties.xml   the settings
rem     RMBC\ ...        a folder for each club: club\, competitions\ and output\
rem
rem and puts LakeMark on the desktop and in the Start menu. A new installation gets the clubs
rem from the stick. If this computer already has LakeMark data, only the program is replaced:
rem the data on the computer is left alone, as it may be newer than the stick's. Data from
rem LakeMark 1.x (in a system folder) is moved to 2.0's layout the first time LakeMark starts.
rem Run it again from a newer stick to update the program.

setlocal
set "stick=%~dp0"
if not exist "%stick%lakemark.exe" goto no_program

rem Documents may have been moved, to OneDrive say: ask Windows where it is.
set "docs="
for /f "usebackq delims=" %%d in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('MyDocuments')"`) do set "docs=%%d"
if not defined docs set "docs=%USERPROFILE%\Documents"
set "LAKEMARK=%docs%\LakeMark"

echo Installing LakeMark in %LAKEMARK%
echo.
if not exist "%LAKEMARK%" mkdir "%LAKEMARK%"
copy /y "%stick%lakemark.exe" "%LAKEMARK%\lakemark.exe" >nul || goto cannot_copy
if exist "%stick%README.txt" copy /y "%stick%README.txt" "%LAKEMARK%\" >nul
rem LakeMark 1.x kept its README in the system folder.
if exist "%LAKEMARK%\system\README.txt" del "%LAKEMARK%\system\README.txt"

if exist "%LAKEMARK%\properties.xml" goto keep_data
if exist "%LAKEMARK%\system\properties.xml" goto keep_old_data

rem A new installation: the stick's settings and clubs (each club's own files and competitions).
if exist "%stick%properties.xml" copy /y "%stick%properties.xml" "%LAKEMARK%\" >nul
set "copied="
for /d %%c in ("%stick%*") do if exist "%%c\club\%%~nxcClub.xml" (
    xcopy "%%c\club" "%LAKEMARK%\%%~nxc\club" /e /i /q /y >nul || goto cannot_copy
    if exist "%%c\competitions" xcopy "%%c\competitions" "%LAKEMARK%\%%~nxc\competitions" /e /i /q /y >nul || goto cannot_copy
    if not exist "%LAKEMARK%\%%~nxc\output" mkdir "%LAKEMARK%\%%~nxc\output"
    set "copied=yes"
)
rem A stick whose data is still laid out for 1.x: copied as it is, and moved on the first start.
if not defined copied if exist "%stick%system\properties.xml" (
    xcopy "%stick%system" "%LAKEMARK%\system" /e /i /q /y >nul || goto cannot_copy
    if exist "%LAKEMARK%\system\start-linux.sh" del "%LAKEMARK%\system\start-linux.sh"
    set "copied=yes"
)
if defined copied (echo Copied the settings and the clubs from the stick.) else (echo The stick has no clubs: LakeMark starts with its sample club, LMBC, to try it on.)
goto shortcuts

:keep_data
echo This computer already has LakeMark data: it is left as it is, and only the program
echo is updated. To bring a club over from the stick, use File, Import club.
goto shortcuts

:keep_old_data
echo This computer has LakeMark data from before version 2.0. Only the program is updated:
echo the first time it starts, LakeMark moves the data to its new layout, keeping a copy of
echo the old as it was.

:shortcuts
powershell -NoProfile -Command "$shell = New-Object -ComObject WScript.Shell; foreach ($folder in 'Desktop', 'Programs') { $link = $shell.CreateShortcut([Environment]::GetFolderPath($folder) + '\LakeMark.lnk'); $link.TargetPath = $env:LAKEMARK + '\lakemark.exe'; $link.WorkingDirectory = $env:LAKEMARK; $link.Save() }"
if errorlevel 1 (echo Could not make the shortcuts: start LakeMark from the LakeMark folder in Documents.) else (echo Put LakeMark on the desktop and in the Start menu.)

echo.
echo Done. Start LakeMark from the desktop. You can unplug the stick: the computer has its
echo own copy now, and the results you enter there stay on the computer.
echo.
choice /m "Start LakeMark now"
if errorlevel 2 goto end
start "" "%LAKEMARK%\lakemark.exe"
goto end

:no_program
echo Cannot find lakemark.exe beside this file. Run install-windows.bat from the LakeMark
echo folder on the stick.
pause
goto end

:cannot_copy
echo Could not copy the files to %LAKEMARK%.
echo If LakeMark is running, close it and try again.
pause

:end
endlocal
