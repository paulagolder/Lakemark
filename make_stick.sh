#!/usr/bin/env bash
# Put the portable copy on a USB stick, with the clubs' data:
#
#     ./make_stick.sh /run/media/$USER/STICK                data from ~/Documents/LakeMark
#     ./make_stick.sh /run/media/$USER/STICK ~/other-data   data from another folder
#
# Puts the quick-start guide, "LakeMark quick-start.pdf" (portable/), at the top of the stick and
# makes STICK/LakeMark/ (see portable/README.txt), renaming the Lakemark folder of an older stick:
#
#     lakemark             the program for Linux
#     lakemark.exe         the program for Windows
#     install-windows.bat  installs LakeMark on a Windows computer, in Documents\LakeMark
#     README.txt           how the stick works (and the sign that the data is on the stick)
#     start-linux.sh       for a Linux computer that will not run programs from a stick
#     properties.xml       the settings
#     RMBC/ ...            a folder for each club: club/, competitions/ and output/
#
# Builds the program first (./build_linux.sh) if it is missing or older than the code.
# The Windows program cannot be built on Linux, so it is downloaded from the GitHub release of
# this version (v1.07 for version 1.07 in app/__init__.py) and kept in dist/ for next time. With
# no release of this version yet, or no internet, the stick gets the Linux program only.
#
# A new stick gets a copy of the data folder's properties.xml and its clubs (club/ and
# competitions/; not the exports). A stick that already has clubs only gets the new program,
# README and launcher: the data on it is left alone, as it may be newer than this computer's. A
# stick from LakeMark 1.x (its data in a system folder) has its data moved to 2.0's layout
# there and then (lakemark --upgrade), keeping the old as it was (see app/storage/upgrade.py).
# This computer's data must be in 2.0's layout before it is copied: start LakeMark 2.0 once.

set -euo pipefail
cd "$(dirname "$0")"

if [ $# -lt 1 ] || [ $# -gt 2 ]; then
    sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'
    exit 2
fi
stick="${1%/}"
data="${2:-$HOME/Documents/LakeMark}"
data="${data%/}"
portable=dist/LakeMark
target="$stick/LakeMark"

if ! [ -d "$stick" ] || ! [ -w "$stick" ]; then
    echo "Cannot write to $stick: is the stick plugged in? The sticks plugged in now:" >&2
    ls -d /run/media/"$USER"/* /media/"$USER"/* 2>/dev/null | sed 's/^/    /' >&2 || true
    exit 1
fi
[ -d "$data" ] || { echo "No data folder $data" >&2; exit 1; }

# Sticks made before version 1.10 have a Lakemark folder: rename it LakeMark, keeping its data.
# FAT and exFAT sticks ignore case in names, so it goes by way of another name.
if ls "$stick" | grep -qx Lakemark && ! ls "$stick" | grep -qx LakeMark; then
    echo "Renaming $stick/Lakemark to LakeMark ..."
    mv "$stick/Lakemark" "$stick/LakeMark.renaming" && mv "$stick/LakeMark.renaming" "$target"
fi

# Build if there is no program yet, or the code has changed since it was built.
if [ ! -f "$portable/lakemark" ] ||
   [ -n "$(find main.py app portable -newer "$portable/lakemark" -type f -print -quit)" ]; then
    echo "Building the program first..."
    ./build_linux.sh >/dev/null
fi

echo "Putting the program on $target ..."
mkdir -p "$target"
cp "$portable/lakemark" "$portable/install-windows.bat" "$portable/README.txt" \
    "$portable/start-linux.sh" "$target/"
# A stick from 1.x had these in its system folder: take them out, so the old launcher cannot
# start the new program on the old folder, and a system folder with nothing else in it goes.
rm -f "$target/system/README.txt" "$target/system/start-linux.sh"
rmdir "$target/system" 2>/dev/null || true
cp "portable/LakeMark quick-start.pdf" "$stick/"
# Sticks made before version 1.15 have the guide under its old name.
rm -f "$stick/LakeMark quick-start for Brian.pdf"

# The Windows program, from this version's GitHub release.
version="$(sed -n 's/^__version__ = "\(.*\)".*/\1/p' app/__init__.py)"
windows="dist/lakemark-$version-windows.exe"
repo="$(git remote get-url origin 2>/dev/null | sed 's|\.git$||')"
repo="${repo:-https://github.com/paulagolder/Lakemark}"
if [ ! -s "$windows" ]; then
    echo "Downloading the Windows program (version $version)..."
    if curl -fsSL -o "$windows.part" "$repo/releases/download/v$version/lakemark-$version-windows.exe"; then
        mv "$windows.part" "$windows"
    else
        rm -f "$windows.part"
    fi
fi
if [ -s "$windows" ]; then
    cp "$windows" "$target/lakemark.exe"
    windows_note="Windows: double-click lakemark.exe, or install-windows.bat to install LakeMark
on that computer (in Documents\\LakeMark, with a desktop shortcut)."
else
    windows_note="No Windows program: version $version is not released on GitHub yet (tag v$version
and push it), or there is no internet. Run this again once it is."
    [ -f "$target/lakemark.exe" ] && windows_note="$windows_note
The lakemark.exe already on the stick is from an older version."
fi

# A club folder is one holding club/<abbreviation>Club.xml: RMBC/club/RMBCClub.xml.
clubs_in() {
    for folder in "$1"/*/; do
        folder="${folder%/}"
        [ -f "$folder/club/$(basename "$folder")Club.xml" ] && basename "$folder"
    done
    return 0
}

if [ -d "$target/system" ]; then
    echo "The stick has data from LakeMark 1.x: moving it to 2.0's layout ..."
    if ! "$portable/lakemark" --data "$target" --upgrade; then
        echo "Not all of the stick's data could be moved (see above). Put that right and run this" >&2
        echo "again, or start LakeMark from the stick: it finishes the move." >&2
    fi
elif [ -n "$(clubs_in "$target")" ]; then
    echo "The stick already has clubs: left as they are (program updated only)."
else
    if [ -d "$data/system" ]; then
        echo "$data is still laid out for LakeMark 1.x. Start LakeMark 2.0 once on this" >&2
        echo "computer (it moves the data to the new layout), then run this again." >&2
        exit 1
    fi
    echo "Copying the data from $data ..."
    copied=""
    for club in $(clubs_in "$data"); do
        mkdir -p "$target/$club/output"
        cp -r "$data/$club/club" "$target/$club/"
        [ -d "$data/$club/competitions" ] && cp -r "$data/$club/competitions" "$target/$club/"
        copied="$copied $club"
    done
    [ -f "$data/properties.xml" ] && cp "$data/properties.xml" "$target/"
    echo "Copied the settings and the clubs:${copied:- none}."
fi

echo "Writing everything to the stick..."
sync

echo
echo "Done: $target"
if "$target/lakemark" --version >/dev/null 2>&1; then
    echo "The program runs straight from the stick: double-click lakemark (in the Files app,"
    echo "right-click > Run as a Program if double-clicking does not start it)."
else
    fstype="$(findmnt -n -o FSTYPE --target "$target" 2>/dev/null || true)"
    echo "Note: this computer will not run programs straight from the stick${fstype:+ ($fstype)}."
    echo "Start it with:   bash \"$target/start-linux.sh\""
    if [ "$fstype" = vfat ]; then
        echo "Linux only runs .exe, .bat and .com files from FAT32 sticks. A stick formatted"
        echo "exFAT runs it directly, and still works on Windows."
    fi
fi
echo "$windows_note"
echo "Eject the stick before you unplug it."
