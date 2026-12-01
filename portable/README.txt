LakeMark - portable copy
========================

For whoever sets up or looks after the USB stick. The LakeMark folder holds everything
the program needs:

    lakemark             the program for Linux. Double-click it, or run it from a terminal.
    lakemark.exe         the program for Windows. Double-click it.
    install-windows.bat  installs LakeMark on a Windows computer: see below.
    README.txt           this file. Keep it here: it tells the program that its data is
                         in this folder, on the stick.
    start-linux.sh       for a Linux computer that will not run programs from a stick.
    properties.xml       the program's settings (made the first time it runs).
    RMBC\ ...            a folder for each club, named by its abbreviation, with:
        club\            the club's own files: its sailors, boat classes, logo and reports.
        competitions\    its competitions.
        output\          what you export: web pages, PDF reports and CSV files.
                         This is the folder you will want to open.
    backups\             copies kept when LakeMark moved its data to the new layout (2.0).

The program looks after the club and competitions folders: leave them alone. Each keeps a
backups folder of earlier versions of its files, and of deleted competitions.

Both programs use the same folders, so the results are the same whichever computer you use.
Keep them together: copy or back up the whole LakeMark folder.

The program opens with the club chosen last (File > Choose club changes club). To open a
particular club, start it with the club's abbreviation:

    lakemark --club CwMBC            (lakemark.exe --club CwMBC on Windows)

Close the program before you unplug the USB stick.

The first time on a Windows computer, Windows may say "Windows protected your PC", as the
program is not code-signed: click More info, then Run anyway.

A stick from LakeMark 1.x
-------------------------
Before version 2.0 the clubs were all in a folder called system, with the exports in output.
The first time LakeMark 2.0 starts, it moves them to the layout above. It saves each club as
it was in backups\ first, and keeps the old folder, renamed "system (before 2.0)", so nothing
is lost. Each club's exports move into its own output folder, and anything left in the old
output folder goes into backups\ as "output (before 2.0)". Older versions of LakeMark cannot
read the new layout: update every copy (the stick, and any computer it was installed on) to 2.0.

Installing on a Windows computer
--------------------------------
Double-click install-windows.bat. It makes a LakeMark folder in Documents, laid out like this
one, copies the program into it and puts LakeMark on the desktop and in the Start menu.

The first time, it copies the clubs and settings from the stick. From then on the computer keeps
its own results: what you enter there stays on the computer and does not go onto the stick. To
move a club between the two, use Club > Export club and File > Import club.

To update the program, run install-windows.bat again from a stick with the newer version: it
replaces the program and leaves the computer's clubs and results alone (moving them to the new
layout, the first time 2.0 starts, if they are from 1.x).

If the program will not start on Linux
--------------------------------------
Some Linux systems do not let programs run straight from a USB stick. Open a terminal and run

    bash /path/to/LakeMark/start-linux.sh

(drag start-linux.sh into the terminal window to type its path). It copies the program to a
temporary folder, runs it from there with the data on the stick, and tidies up afterwards.

In the Files app, double-clicking may open the program as a document instead of running it:
right-click it and choose "Run as a Program".
