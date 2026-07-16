# PDF Size Compressor Skill

Compress a PDF under a strict upload cap while retaining all pages and checking the final result.

## Use in Codex

The skill is installed in the local Codex skills directory. Start a new task and ask, for example:

`/pdf-size-compressor-skill Compress C:\\file.pdf below 10 MB and verify it.`

## Command-line use

```powershell
pip install -r requirements.txt
powershell -NoProfile -ExecutionPolicy Bypass -File .\pdf-size-compressor-skill.ps1 --check-prereqs
powershell -NoProfile -ExecutionPolicy Bypass -File .\pdf-size-compressor-skill.ps1 --input "C:\path\source.pdf" --output "C:\path\compressed.pdf" --max-mb 10
```

The tool keeps the source unchanged and creates the output only after a candidate passes both page-count and file-size checks.
If dependencies are missing, `--check-prereqs` returns a JSON result listing the missing packages.
`-ExecutionPolicy Bypass` applies only to that command and does not change the computer's PowerShell policy.

On macOS or Linux, install the skill for compatible agents with:

```sh
sh ./install.sh
```

## Compression modes

- `--mode fast` (default): existing behavior. Stops at the first profile that meets the size cap, making it the quickest option.
- `--mode quality`: starts at 300 DPI and works downward until it finds the sharpest configured result below the size cap. Use it for portfolios, design boards, small text, and detailed linework. It can take longer; unsafe render sizes are skipped to avoid memory failures.

For example:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\pdf-size-compressor-skill.ps1 --input "C:\path\board.pdf" --output "C:\path\board-under-200mb.pdf" --max-mb 200 --min-dpi 100 --mode quality
```

## Quality tradeoff

For aggressive limits, the output uses page images rather than preserving a selectable text layer. Use `--min-dpi 100` when fine text is important; use the default 60 only when the file-size limit is strict.
