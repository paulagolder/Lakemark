# Security check

The program was checked with [Bandit](https://bandit.readthedocs.io/), the standard security
checker for Python code (from the Python Code Quality Authority). Run it again at any time:

    pipx install bandit        # once
    ./security_check.sh        # writes the report into build/security/

## What the program does outside its own files

- It uses Python's standard library, and one other package, fpdf2 (with Pillow and fontTools,
  which it uses), to write the PDF reports (`requirements.txt`, `app/services/notice_pdf.py`).
- It does not use the network: there is no `socket`, `urllib`, `requests` or `http` in the code.
  It does not run code it reads (`eval`, `exec`, `pickle`).
- It reads and writes its XML files in its data folder (`Documents/LakeMark`, or the folder
  beside the program on a stick), and writes exported pages, PDF reports and CSV files in each
  club's `output` folder.
- It makes a `.bak` copy of a file in a `backups` folder beside it before replacing it, and a
  deleted competition or report goes there too (`app/storage/xml_file.py`).
- The first time version 2.0 starts on data from 1.x (a `system` folder), it copies each club
  into the new layout by way of a zip file in `backups`, and renames the old folder
  `system (before 2.0)`: it never deletes the old data (`app/storage/upgrade.py`).
- **Club > club details > Choose picture...** copies the picture the user picks into the
  club's folder as its logo; only PNG and GIF files are accepted (`app/storage/club_store.py`).
- **Club > Export club...** writes a zip file where the user chooses. **File > Import club...**
  unpacks a zip file the user picks into the data folder, only if it is one club's folder, laid
  out by 2.0 or by 1.x: no names leading outside it, no folders but the club's own, at most
  2,000 files and 200 MB, and never over a club or folder that is already there
  (`app/storage/club_transfer.py`).
- After **Export HTML** it opens the page in the web browser (`app/ui/browser.py`).

## Bandit's findings, and what they mean

**Reading XML (B405, B314).** Python's XML reader can be attacked with a crafted file (an "XML
bomb", which expands until the computer runs out of memory). Every XML file is read through
`parse_xml` in `app/storage/xml_file.py`, which refuses any file with a `<!DOCTYPE>` or
`<!ENTITY>` declaration, the only way such attacks work (the program's own files never have
one), and any file that is not UTF-8. Those lines are marked `# nosec` with this reason, so
Bandit lists them as skipped rather than as issues. `tests/storage/test_xml_file.py` checks
that a bomb is refused by every reader.

**Running another program (B404, B603, Low).** `app/ui/browser.py` runs `xdg-open` to show an
exported page in the web browser. It is called with a fixed program name and the page's path,
and without a shell, so nothing typed into the program can change what is run. These are left
visible in the report for a reader to see.

## What a clean report does and does not show

Bandit looks for risky patterns in code. A clean report means no dangerous calls are hidden in
the code; it cannot prove the program only does what this file says. For that, the code is
small enough (about 7,400 lines of Python in `app/`) for anyone who reads Python to look over.
