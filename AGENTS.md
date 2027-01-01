# KOMPAS Hole Table 4.1 — local Windows development

## Scope
This is a Python/Tkinter desktop application for KOMPAS-3D v25 on native Windows. Two independent workflows: M3D feature names and CDW hole marking/summary/coordinate tables. Corporate STK colors, logo, icons and controls must stay; no background pattern, no demo mode, no PowerShell dependency. Do not change unrelated functionality for a UI request.

## Local verification
- Use native Windows Python (not WSL or a cloud environment) in the same interactive Windows user session as the already-running KOMPAS instance. No automatic launch of a second KOMPAS instance. Do not elevate privileges or bypass workspace/sandbox policy.
- Ask the user to open only saved test copies of M3D and associated CDW in KOMPAS and check their links; leave originals untouched. Do not inspect unrelated files or documents. Obtain explicit permission before CAD writes; keep permission scoped to specified copies.
- Use `Run_Windows.cmd windows_entry.py test` (no KOMPAS required) and `Run_Windows.cmd windows_entry.py check-both` (reads both open saved test docs, restores active document; no CAD writes). For active document only: `Run_Windows.cmd windows_entry.py check`. Check exit codes and KOMPAS_live_check.txt. Commands without pause are suitable for a local terminal. Check scope before running check-both.
- If COM access fails, inspect the actual HRESULT and SDK wrapper in the installed environment. Request the minimum needed command permission if available; do not claim tests passed without evidence. If access remains blocked, stop and report. Diagnose.cmd / `Run_Windows.cmd windows_entry.py diagnose` provides diagnostic details.
- For actual writing tests, after approval, use the app workflows or narrowly scoped API calls on test copies: analyze model, verify features and standards, apply names, read back names, update a modified test hole, analyze drawing view(s), resolve uncertain centres, compare physical hole counts, mark, insert editable summary and A4 coordinate tables, verify layers and geometry/frames. Do not silently confirm unknown data or delete existing content. Do not save CAD documents without explicit user approval. Follow CHECKLIST_KOMPAS_RU.txt.
- Keep an untouched source copy or version control. Re-run regression tests after edits. Separate mock results from real CAD read and write results. Report each tested document type, test result, skipped scenarios, remaining blockers. Keep reports free of confidential model data where possible; review logs before sending them externally.

## Code
- `main.py` UI; `stk_theme.py` theme; `kompas.py` COM API adapter; `connection.py` explicit interface binding; `core.py`, `thread_standards.py`, `view_geometry.py` domain logic; `windows_entry.py` native launcher; `check_kompas.py` read-only check.
- `test*.py` includes mocks; a green suite does not prove KOMPAS integration. The live check does not create markings/tables or verify complete physical geometry.
- Preserve ESКD designation logic and the shared frozen marking plan, thread catalog standards, separate coordinate columns and A4 pagination.
