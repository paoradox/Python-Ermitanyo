\# Ermitanyo: Highlight-to-Answer Overlay



\[!\[Website](https://img.shields.io/badge/website-offline-02aaff?style=for-the-badge\&logo=githubpages)](https://paoradox.github.io/)

\[!\[Built with](https://img.shields.io/badge/built\_with-Python-3776AB?style=for-the-badge\&logo=python)](https://www.python.org/)



A lightweight Python tool that reads highlighted text and shows a one-sentence answer in a semi-transparent overlay. Solves math offline with SymPy, looks up factual questions via Wikipedia and DuckDuckGo, and logs every result to a folder of your choice.



Designed for personal review workflows: highlight anything with the mouse, get a short answer, keep going. Runs from source or as a standalone Windows `.exe` with no Python installation required on the target machine.



\## Features



\- \*\*Highlight-to-answer\*\* — select text anywhere, get a one-sentence answer

\- \*\*Math solver\*\* — offline SymPy engine for arithmetic, algebra, calculus, and percentages

\- \*\*Unicode math support\*\* — handles `𝑥`, `𝑦`, bold/italic/sans-serif/mono variants from Word, Google Docs, and phone keyboards

\- \*\*Auto-solve equations\*\* — `4x − 3(2x − 5) = 11` solves to `x = 2` with no `solve` keyword needed

\- \*\*Text lookups\*\* — Wikipedia (direct title → full-text search) and DuckDuckGo fallback for factual questions

\- \*\*Overlay mode\*\* — semi-transparent popup that auto-hides after 4 seconds, position configurable (7 positions)

\- \*\*Opacity options\*\* — `0`, `55` (default), `100`

\- \*\*Tray support\*\* — minimize to system tray, toggle enable/disable from tray menu

\- \*\*Custom icon\*\* — load your own `.ico` at runtime

\- \*\*Optional logging\*\* — save every highlight + answer to a log file (disabled by default)

\- \*\*Double-key exit\*\* — press any key twice (default: `Alt`) to exit

\- \*\*Single-instance guard\*\* — Windows named mutex prevents duplicate launches

\- \*\*Atomic settings save\*\* — configuration persists across restarts via `ermitanyo.cfg`



\## Application Modes



| Mode | Purpose | Needs internet? |

| --- | --- | --- |

| \*\*Overlay\*\* | Semi-transparent popup near screen edge | No (math) / Yes (text lookups) |

| \*\*Tray\*\* | Background tool after clicking START | Same as above |



\## Tech Stack



\- \*\*Language:\*\* Python 3.8+

\- \*\*Math engine:\*\* SymPy — symbolic math, offline

\- \*\*GUI / Overlay:\*\* tkinter (built-in) — launcher window + overlay window

\- \*\*Tray:\*\* pystray — system tray icon

\- \*\*Icon rendering:\*\* Pillow — `.ico` → PNG for Tk

\- \*\*Mouse listener:\*\* pynput — detect selection release globally

\- \*\*Keyboard hooks:\*\* keyboard — double-key exit detection

\- \*\*Clipboard:\*\* pyperclip — read highlighted text

\- \*\*HTTP:\*\* requests — Wikipedia + DuckDuckGo API

\- \*\*Packaging:\*\* PyInstaller — `--onefile` standalone `.exe`



\## Project Structure



```text

Python-Ermitanyo/

├─ ermitanyo.py              ← main script

├─ ermitanyo\_icon.ico        ← exe icon (optional, used by --icon at build)

├─ ermitanyo.cfg             ← settings (created on first change)

├─ ermitanyo.log             ← log file (only if a log folder is set)

├─ ermitanyo\_error.log       ← fatal error trace (only on crash)

├─ requirements.txt          ← dependencies

├─ README.md

└─ dist/

&#x20;  └─ ermitanyo.exe          ← built standalone executable

```



\## Requirements



```

sympy

keyboard

pyperclip

requests

pynput

pystray

pillow

pyinstaller

```



Save as `requirements.txt` and run `pip install -r requirements.txt`.



\## Running the Application



\### Option 1 — Plain script (any OS)



```bash

git clone https://github.com/<your-username>/Python-Ermitanyo.git

cd Python-Ermitanyo

pip install -r requirements.txt

python ermitanyo.py

```



1\. Pick an \*\*overlay position\*\* from the dropdown

2\. Pick an \*\*opacity\*\* (`0`, `55`, `100`)

3\. Optionally set a \*\*log folder\*\* (no logs written if left blank)

4\. Optionally set a \*\*custom icon\*\* (`.ico` file)

5\. Optionally change the \*\*exit key\*\* (blank = Alt, or any single character)

6\. Click \*\*START\*\* → the launcher hides to the tray



Now highlight text anywhere on your screen. After a 0.6s delay the overlay appears with a one-sentence answer, then auto-hides after 4 seconds.



Press your \*\*exit key twice\*\* (default: Alt) to close completely.



\### Option 2 — Built Windows executable (`ermitanyo.exe`)



Prerequisites: Python 3.8+ with pip, and `pyinstaller` installed.



```powershell

pip install pyinstaller

python -m PyInstaller --onefile --noconsole --name ermitanyo `

&#x20; --hidden-import=sympy `

&#x20; --hidden-import=keyboard `

&#x20; --hidden-import=pyperclip `

&#x20; --hidden-import=pynput `

&#x20; --hidden-import=pynput.keyboard.\_win32 `

&#x20; --hidden-import=pynput.mouse.\_win32 `

&#x20; --hidden-import=requests `

&#x20; --hidden-import=pystray `

&#x20; --hidden-import=PIL `

&#x20; --hidden-import=PIL.ImageDraw `

&#x20; --hidden-import=PIL.ImageEnhance `

&#x20; --hidden-import=multiprocessing `

&#x20; --hidden-import=tkinter `

&#x20; ermitanyo.py

```



Then double-click `dist\\ermitanyo.exe`. Copy it to any Windows machine — no Python installation required on the target.



If Explorer shows the old icon after a rebuild, copy the exe to a new folder to bypass the Windows icon cache.



\## When to Rebuild



| Changed file/folder | Rebuild required? |

| --- | --- |

| `ermitanyo.py` | Yes. Re-run the PyInstaller command. |

| `ermitanyo\_icon.ico` | Yes. Re-run with `--icon=ermitanyo\_icon.ico`. |

| `ermitanyo.cfg` | No. It's a settings file — edited by the app at runtime. |

| `requirements.txt` | `pip install -r requirements.txt` first, then rebuild. |



\## Overlay Positions



| Choice | Placement |

| --- | --- |

| `TOP-LEFT` | 30px from left, 30px from top |

| `TOP-CENTER` | horizontally centered, 30px from top |

| `TOP-RIGHT` | 30px from right, 30px from top |

| `BOTTOM-LEFT` | 30px from left, 60px from bottom |

| `BOTTOM-CENTER` | horizontally centered, 60px from bottom |

| `BOTTOM-RIGHT` | 30px from right, 60px from bottom (default) |

| `CENTER` | dead center of screen |



\## Opacity Options



| Slider | Overlay alpha | Effect |

| --- | --- | --- |

| `0` | `0.00` | Fully invisible |

| `55` | `0.55` | Default (semi-transparent) |

| `100` | `1.00` | Fully visible |



\## Configuration



Settings live in \*\*`ermitanyo.cfg`\*\* next to the exe/script (JSON format). Auto-created on first change, auto-restored on next launch. Atomic writes (`tmp` + `os.replace`) prevent corruption on mid-write crashes.



| Key | Values | Default |

| --- | --- | --- |

| `position` | `top-left`, `top-center`, `top-right`, `bottom-left`, `bottom-center`, `bottom-right`, `center` | `bottom-right` |

| `opacity` | `0`, `55`, `100` | `55` |

| `log\_folder` | Any folder path | \*(none)\* |

| `icon\_path` | Path to `.ico` | \*(none)\* |

| `exit\_key` | Single character, or empty for `alt` | \*(empty = alt)\* |



Delete `ermitanyo.cfg` to reset all settings to defaults.



\## How It Works



1\. \*\*Mouse listener\*\* (`pynput`) detects selection release

2\. \*\*Clipboard capture\*\* simulates `Ctrl+C` and reads the highlighted text

3\. \*\*Math detection\*\* runs first — if the selection looks like math, SymPy solves it offline

4\. \*\*Text lookup\*\* falls back to Wikipedia (direct title → full-text search) → DuckDuckGo Instant Answer

5\. \*\*Answer formatting\*\* trims to one sentence (max 200 chars)

6\. \*\*Overlay\*\* runs in a child process (`multiprocessing`), receives text via queue

7\. \*\*Optional logging\*\* writes to `<log\_folder>/ermitanyo.log`



\## What It Solves



| Input | Works? | Notes |

| --- | --- | --- |

| `2+2` | ✅ | Arithmetic |

| `4x − 3(2x − 5) = 11` | ✅ | Linear equation → `x = 2` |

| `4𝑥 − 3(2𝑥 − 5) = 11` | ✅ | Unicode math letters auto-normalized |

| `x^2 - 5x + 6 = 0` | ✅ | Quadratic → `x = 2, 3` |

| `derivative of x^3` | ✅ | Calculus → `3\*x\*\*2` |

| `integrate x^2` | ✅ | `x\*\*3/3 + C` |

| `15% of 200` | ✅ | `= 30` |

| `limit of sin(x)/x as x -> 0` | ✅ | `= 1` |

| `expand (x+1)^3` | ✅ | `x\*\*3 + 3\*x\*\*2 + 3\*x + 1` |

| `who is alan turing` | ✅ | Wikipedia intro |

| `what is photosynthesis` | ✅ | Wikipedia intro |

| `If a train travels 120 km in 2 hours, what is its speed?` | ❌ | Word problem — needs an LLM |

| `Which of the following is NOT a Python keyword?` | ❌ | Multiple-choice — needs options |



Math solves \*\*completely offline\*\*. Text lookups need internet.



\## Troubleshooting



\### ModuleNotFoundError on first run



Install the dependencies:



```bash

pip install -r requirements.txt

```



\### Selection not detected



Some apps (browsers, Electron apps, elevated windows) block simulated `Ctrl+C`. Try Notepad first to confirm the app works.



\### Exit key does nothing at launch



Make sure you're on v3.12 or later — the exit-key watcher starts immediately after the launcher initializes. Earlier versions required you to press \*\*APPLY EXIT KEY\*\* first.



\### Overlay doesn't appear but log shows answers



The overlay child process was killed by the single-instance mutex (fixed in v3.12). Rebuild with the current script, or verify Task Manager shows \*\*two\*\* `ermitanyo.exe` processes (launcher + overlay child) while running.



\### `keyboard` module fails on Linux



Needs root:



```bash

sudo python ermitanyo.py

```



\### Windows Defender flags the exe



PyInstaller onefile exes commonly false-positive. Right-click → \*\*Properties\*\* → \*\*Unblock\*\*, or add a Defender exclusion for the exe.



\### Icon doesn't change after rebuild



Windows icon cache. Copy the exe to a new folder, or run:



```powershell

python -c "import ctypes; ctypes.OleDLL('shell32').SHChangeNotify(0x08000000, 0x0000, None, None)"

```



\### Second launch doesn't open a second window



That's intentional — the single-instance mutex prevents duplicate launches. Quit the first instance, then launch again.



\### `RuntimeError: Calling Tcl from different apartment`



Fixed in v1.x — the overlay runs in a child process (`multiprocessing`) so Tkinter's threading constraint doesn't apply. If you see this, you're on an older version.



\### Memory usage looks high



Expected: \~120–250 MB while running. SymPy is the biggest contributor (\~60–120 MB). Idle RAM can be reduced by lazy-loading SymPy — see the code comments for the pattern if you want to trim it.



\## Security Notes



This is a personal review tool. It does not store or transmit any credentials.



Implemented protections:



\- \*\*Single-instance mutex\*\* — prevents duplicate launches via a Windows named mutex

\- \*\*Overlay child process\*\* — isolated `multiprocessing.Process` for the tkinter overlay

\- \*\*Atomic settings save\*\* — `tmp` + `os.replace` prevents cfg corruption

\- \*\*No hardcoded secrets\*\* — none exist in the codebase

\- \*\*No telemetry\*\* — no data sent anywhere except Wikipedia + DuckDuckGo API queries you trigger



Recommended operational practices:



\- Use on your own machine only — this tool is not designed for supervised or proctored environments

\- Do not expose the script's network calls to untrusted networks

\- Verify the source of `.exe` builds if you obtained one from someone else

\- Keep Python and pip up to date



\*\*Do not use this tool in academic exams or proctored assessments.\*\* The tool is intended for personal study, research review, and open-book contexts where reference tools are permitted.



\## License



Apache License 2.0



