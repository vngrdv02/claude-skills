---
name: lisp-check
description: Run and visually check AutoLISP / Visual LISP code without AutoCAD. Use every time you write, fix or review AutoLISP (.lsp) for AutoCAD, BricsCAD, ZWCAD or nanoCAD - run lisp-check before giving the code to the user, look at the PNG, fix and rerun until it is right.
---
# lisp-check: test AutoLISP before handing it over

`lisp-check` runs the code in velisp (an AutoLISP interpreter) with stand-ins for AutoCAD functions,
and draws what the code would draw (DXF + PNG). It is installed in every session (`/opt/lisp-check`).

## Workflow (do this every time)
1. Save the code to a file, e.g. /home/user/lisp/<name>.lsp.
2. Run: `lisp-check /home/user/lisp/<name>.lsp --input <values...>`
   - Every `(defun c:NAME ...)` is run separately; `--run c:NAME` picks some.
   - `--input` feeds getpoint/getreal/getint/getdist/getstring/getkword/entsel/ssget **in call order**, written as
     LISP: points `"(0 0)"`, numbers `200.0`, strings `'"M12"'`, nil `nil`. Without input: getpoint gives
     (0 0), (100 0), (200 0)...; getreal 1.0; getint 1; getdist 100.0; getstring "TEXT"; getkword/ssget/entsel nil.
     Pick realistic inputs for the task (sizes the user mentioned).
3. Read the report: `== RESULT: OK` or `ERRORS` with the message and **line in the user's file**.
   INPUT / SETVAR / SSGET / ALERT / WARN lines show what the program asked for and changed.
4. Open the PNG with the Read tool and check the geometry against the task: sizes, positions, counts, text.
   Check printed numbers (areas, lengths) by hand.
5. Fix and rerun until clean. Test edge cases too (other inputs, nil from ssget/getkword = user pressed Enter).
6. Give the user the final code, say it was run in lisp-check, and send the PNG with SendUserFile.
   Say what could not be checked (see limits).

## What is covered
- Syntax: unbalanced parens (with the line where the "(" was opened), bad forms, load errors.
- Runtime errors: unknown functions, wrong argument types, division by zero, nil where a number is expected.
- Drawing: `entmake`/`entmakex` LINE, CIRCLE, ARC, POINT, TEXT, MTEXT, LWPOLYLINE (bulges, closed);
  `command` LINE, PLINE (straight segments), CIRCLE (radius / "_D" / 2 points), ARC (3 points),
  RECTANG, POINT, TEXT. Layer (8) and color (62) go to the DXF.
- Settings commands (LAYER, OSNAP, UNDO, ZOOM, STYLE, UNITS...) are accepted silently;
  other commands are logged as "not drawn by lisp-check".
- getvar/setvar with common system variables; entlast/entget for entities made in the run.
- velisp gaps filled in by lisp-check: polar, distance, angle, inters, rtos, angtos, distof, angtof, trans
  (identity), logand, logior, terpri, vl-catch-all-apply, and a quadrant-correct 2-argument atan.

## Limits (tell the user when the code depends on them)
- Not real AutoCAD: no real drawing database. `ssget`, `entsel`, `nentsel` return what --input gives
  (default nil), so code that loops over a selection is only checked on its empty/nil path; `sslength` 0.
- Not supported: `vla-*` / `vlax-*` (ActiveX), reactors (stubbed as no-ops), DCL dialogs, blocks/INSERT,
  hatches, dimensions, tables, xdata, `findfile` (nil), `cvunit` (value unchanged), UCS (`trans` = identity).
- `rtos` keeps trailing zeros (as with DIMZIN 0); in AutoCAD DIMZIN 8 may drop them.
- velisp does not read exponent numbers like `1e-6`: write `0.000001`.
For ActiveX-heavy code, check the logic parts that do run and say the rest needs a test in AutoCAD.

## Files
DXF, PNG and log go to `lisp-check/` next to the .lsp file (`--out DIR` to change).
Source: tools/lisp-check in https://github.com/vngrdv02/claude-skills (velisp: github.com/ten0s/velisp 0.8.0).
