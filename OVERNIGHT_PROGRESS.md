# PlotPoint — Overnight Progress Log (M4 completion, M5 QA, deployment preparation)

Date: 2026-12-04. Version at end: **1.0.0**.

## Safety
- **Backup.** Before any M5 work, the project was copied to `/home/user/plotpoint_backup_pre_M5/` (working environment only; not in the ZIP).
- **Version control.** The project folder is not a Git repository, so no Git operations were run.
- **Nothing external.** Nothing was published, pushed or deployed, and no external resources were created.
- **No secrets.** The app uses no secrets or environment variables.

## Milestone 1 — M4 completion and integration audit
Done.

**What was built.** The full workstation UI:
- `plotpoint/state.py`, `actions.py` and `panels.py`, with a thin `app.py`.
- Menu bar (File / Edit / View / Tools / Help) and toolbar.
- Explorer, canvas, data table, inspector and status bar.
- Confirmation dialogs, help and keyboard shortcuts.

**Problems found by the audit and fixed:**

| Problem | Fix |
|---|---|
| Dialogs stayed open after a button | Close with `st.rerun()` (D26) |
| Menus stayed open after an item | Keyed popovers (D27) |
| Icons showed as text | CSS fix |
| Layout gaps | CSS fix |
| Undo didn't return to Digitize | Bug fix (D29) |
| Table overflowed at 1280 px | Column widths (D31) |

**Coverage added:**
- `tests/test_app.py`: 32 AppTest tests.
- `tests/e2e/app_e2e.js`: browser checks.
- The M1 canvas suite still runs, against the standalone prototype (D33).

## Milestone 2 — M5 QA against the rubric
Done.

`tests/test_app_qa.py` (36 tests) covers:
- all 4 axis combinations at 3 rotations, through the real widgets;
- inverse-transform tolerance;
- 9 upload formats and modes, an EXIF-rotated JPEG, a multi-page TIFF, and 4 bad files;
- dataset identity, isolation and undo;
- multi-cell table edits;
- an app session that reproduces the handout CSV exactly.

A browser check confirms that shortcut letters typed in a text field are ignored (53rd check).

## Milestone 3 — Documentation
Done.
- `README.md` rewritten. It covers what the app is, features, shortcuts, use, files, local run, tests, Community Cloud deployment and the exact LEARN submission wording.
- `PROJECT_RECORD.md` updated with decisions D26–D34, the test record, bugs fixed, risks and limitations.
- `docs/TA_TESTING_CHECKLIST.md` added: a manual test organised by the rubric.
- `docs/screenshots/` holds 8 final screenshots.
- `tests/fixtures/demo_spectrum.png` added as a sample graph.

## Milestone 4 — Package and independent verification
Done.

**Checks on the working copy:**

| Suite | Result |
|---|---|
| `pytest tests` | 287 passed |
| pyflakes | clean |
| `app_e2e.js` | 53/53 |
| `canvas_e2e.js` | 17/17 |

**Checks on the packaged copy.** The ZIP was extracted into an empty directory and a fresh Python 3.12.3 venv was created from `requirements-dev.txt`:

| Suite | Result |
|---|---|
| `pytest tests` | 287 passed |
| App started from the extracted copy, `app_e2e.js` | 53/53 |
| Prototype started from the extracted copy, `canvas_e2e.js` | 17/17 |

## Not done (needs the owner)
1. Create the GitHub repository and upload the folder.
2. Deploy on Streamlit Community Cloud with Python 3.12.
3. Run `docs/TA_TESTING_CHECKLIST.md` on the live URL.
4. Submit `app.py` and the ZIP on LEARN, with the app URL in the comment box.

**Live deployment has not been tested by the developer.**
