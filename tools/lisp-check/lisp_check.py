#!/usr/bin/env python3
"""lisp-check: run AutoLISP outside AutoCAD (velisp) and draw what it would draw.

Usage: lisp-check FILE.lsp [--run c:NAME ...] [--input VALUE ...] [--out DIR]

1. Rewrites the code for velisp: variadic AutoCAD calls (command, getpoint, ...) become calls with one
   list to stubs from prelude.lsp; the defun "/" separator is normalised. Line numbers are kept.
2. Loads the file in velisp (syntax and load-time errors), then runs each c: command (or --run ones).
3. Turns logged entmake/command calls into DXF and PNG (ezdxf + matplotlib).
--input values feed getpoint/getreal/getstring/... in order, as LISP: --input "(0 0)" "(100 50)" 2.5 '"abc"'.
"""
import argparse, math, os, re, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.realpath(__file__))
VELISP = os.environ.get("VELISP_HOME", "/opt/velisp")
VARIADIC = {"command", "command-s", "vl-cmdf", "getpoint", "getcorner", "getdist", "getangle", "getorient",
            "getreal", "getint", "getstring", "getkword", "initget", "entsel", "nentsel", "ssget",
            "vlr-command-reactor", "vlr-object-reactor", "vlr-editor-reactor",
            "rtos", "angtos", "distof", "angtof", "inters", "trans", "logand", "logior", "atan"}
STUBBED_AS = {"vlr-command-reactor": "lc-vlr-noop", "vlr-object-reactor": "lc-vlr-noop",
              "vlr-editor-reactor": "lc-vlr-noop"}


# ---------------------------------------------------------------- tokenizer / rewriter
def tokenize(src):
    toks, i, n = [], 0, len(src)
    while i < n:
        c = src[i]
        if c in " \t\r\n":
            j = i
            while j < n and src[j] in " \t\r\n":
                j += 1
            toks.append(("WS", src[i:j]))
            i = j
        elif c == ";":
            if src.startswith(";|", i):
                j = src.find("|;", i + 2)
                j = n if j < 0 else j + 2
            else:
                j = src.find("\n", i)
                j = n if j < 0 else j
            toks.append(("COM", src[i:j]))
            i = j
        elif c == '"':
            j = i + 1
            while j < n and src[j] != '"':
                j += 2 if src[j] == "\\" else 1
            toks.append(("STR", src[i:j + 1]))
            i = j + 1
        elif c in "()'":
            toks.append(({"(": "LP", ")": "RP", "'": "Q"}[c], c))
            i += 1
        else:
            j = i
            while j < n and src[j] not in " \t\r\n()';\"":
                j += 1
            toks.append(("ATOM", src[i:j]))
            i = j
    return toks


def rewrite(src):
    toks = tokenize(src)
    out, stack, i = [], [], 0

    def next_sig(k):
        while k < len(toks) and toks[k][0] in ("WS", "COM"):
            k += 1
        return k

    def child_started():
        if stack:
            stack[-1]["kids"] += 1

    while i < len(toks):
        kind, text = toks[i]
        if kind == "LP":
            parent = stack[-1] if stack else None
            is_params = parent and ((parent["kind"] == "defun" and parent["kids"] == 2) or
                                    (parent["kind"] == "lambda" and parent["kids"] == 1))
            if not (out and out[-1] == "'"):
                child_started()
            if is_params:  # rebuild "(a b / c d)" in velisp's exact form, keep newlines
                j, depth, atoms, nl = i + 1, 0, [], 0
                while j < len(toks) and not (toks[j][0] == "RP" and depth == 0):
                    t = toks[j]
                    if t[0] == "LP": depth += 1
                    elif t[0] == "RP": depth -= 1
                    elif t[0] == "ATOM": atoms.append(t[1])
                    nl += t[1].count("\n")
                    j += 1
                if "/" in atoms:
                    k = atoms.index("/")
                    txt = "(" + " ".join(atoms[:k]) + " / " + " ".join(atoms[k + 1:]) + ")"
                else:
                    txt = "(" + " ".join(atoms) + ")"
                out.append(txt + "\n" * nl)
                i = j + 1
                continue
            k = next_sig(i + 1)
            head = toks[k][1].lower() if k < len(toks) and toks[k][0] == "ATOM" else ""
            if head in VARIADIC:
                out.append("(" + STUBBED_AS.get(head, "lc-" + head) + " (list")
                stack.append({"kind": "var", "kids": 1})
                i = k + 1
                continue
            frame = {"kind": {"defun": "defun", "defun-q": "defun", "lambda": "lambda"}.get(head, "list"), "kids": 0}
            stack.append(frame)
            out.append("(")
            if head == "/":  # "( / 10 2)" -> "(/ 10 2)"
                i = k
            else:
                i += 1
            continue
        if kind == "RP":
            frame = stack.pop() if stack else {"kind": "list"}
            out.append("))" if frame["kind"] == "var" else ")")
            i += 1
            continue
        if kind in ("ATOM", "STR", "Q"):
            # a quote starts a child; the quoted expression right after it does not count again
            if not (out and out[-1] == "'"):
                child_started()
            if kind == "ATOM" and text == "/" and out and out[-1].endswith(" ") and stack and stack[-1]["kids"] > 1:
                out[-1] = out[-1][:-1] + "\t"  # avoid the " / " token outside parameter lists
        out.append(text)
        i += 1
    return "".join(out)


def paren_check(src):
    """Report unclosed "(" and extra ")" with line numbers (velisp only says <EOF>)."""
    line, opened, errs = 1, [], []
    for kind, text in tokenize(src):
        if kind == "LP":
            opened.append(line)
        elif kind == "RP":
            if opened:
                opened.pop()
            else:
                errs.append(f"Error: extra ')' at line {line}")
        line += text.count("\n")
    for l in opened:
        errs.append(f"Error: '(' opened at line {l} is never closed")
    return errs


def c_commands(src):
    sig = [t for t in tokenize(src) if t[0] not in ("WS", "COM")]  # skips comments and strings
    names = [sig[k + 2][1] for k in range(len(sig) - 2)
             if sig[k][0] == "LP" and sig[k + 1][0] == "ATOM" and sig[k + 1][1].lower() in ("defun", "defun-q")
             and sig[k + 2][0] == "ATOM" and sig[k + 2][1].lower().startswith("c:")]
    seen = []
    for n in names:
        if n.lower() not in [s.lower() for s in seen]:
            seen.append(n)
    return seen


# ---------------------------------------------------------------- LISP data reader (for the log)
def read_lisp(s):
    toks = re.findall(r'"(?:\\.|[^"\\])*"|\(|\)|\.(?=[\s)])|[^\s()]+', s)
    pos = 0

    def atom(t):
        if t.startswith('"'):
            return bytes(t[1:-1], "utf-8").decode("unicode_escape") if "\\" in t else t[1:-1]
        if t.lower() == "nil":
            return None
        try:
            return int(t)
        except ValueError:
            pass
        try:
            return float(t)
        except ValueError:
            return t

    def expr():
        nonlocal pos
        t = toks[pos]; pos += 1
        if t == "(":
            items, tail = [], None
            while toks[pos] != ")":
                if toks[pos] == ".":
                    pos += 1
                    tail = expr()
                    continue
                items.append(expr())
            pos += 1
            return ("DOT", items, tail) if tail is not None or (items and False) else items
        return atom(t)

    return expr()


def group(lst, code):
    for it in lst:
        if isinstance(it, tuple) and it[0] == "DOT" and it[1] and it[1][0] == code:
            return it[2]
        if isinstance(it, list) and it and it[0] == code:
            return it[1:]
    return None


def groups(lst, code):
    r = []
    for it in lst:
        if isinstance(it, tuple) and it[0] == "DOT" and it[1] and it[1][0] == code:
            r.append(it[2])
        elif isinstance(it, list) and it and it[0] == code:
            r.append(it[1:])
    return r


def pt(v):
    if isinstance(v, list) and len(v) >= 2 and all(isinstance(x, (int, float)) for x in v[:3]):
        return (float(v[0]), float(v[1]))
    return None


# ---------------------------------------------------------------- drawing
def add_entmake(msp, lst, notes):
    typ = str(group(lst, 0) or "").upper()
    attrs = {"layer": str(group(lst, 8) or "0")}
    col = group(lst, 62)
    if isinstance(col, int):
        attrs["color"] = col
    if typ == "LINE":
        msp.add_line(pt(group(lst, 10)), pt(group(lst, 11)), dxfattribs=attrs)
    elif typ == "CIRCLE":
        msp.add_circle(pt(group(lst, 10)), float(group(lst, 40)), dxfattribs=attrs)
    elif typ == "ARC":
        msp.add_arc(pt(group(lst, 10)), float(group(lst, 40)), math.degrees(float(group(lst, 50))),
                    math.degrees(float(group(lst, 51))), dxfattribs=attrs)
    elif typ == "POINT":
        msp.add_point(pt(group(lst, 10)), dxfattribs=attrs)
    elif typ in ("TEXT", "MTEXT"):
        h = float(group(lst, 40) or 2.5)
        rot = math.degrees(float(group(lst, 50) or 0))
        txt = str(group(lst, 1) or "")
        if typ == "MTEXT":
            msp.add_mtext(txt, dxfattribs={**attrs, "char_height": h, "insert": pt(group(lst, 10))})
        else:
            msp.add_text(txt, height=h, rotation=rot, dxfattribs=attrs).set_placement(pt(group(lst, 10)))
    elif typ == "LWPOLYLINE":
        pts = [pt(p) for p in groups(lst, 10)]
        bulges = [float(b) for b in groups(lst, 42)]
        if len(bulges) == len(pts):
            pts = [(x, y, 0, 0, b) for (x, y), b in zip(pts, bulges)]
            fmt = "xyseb"
        else:
            fmt = "xy"
        closed = bool((group(lst, 70) or 0) & 1)
        msp.add_lwpolyline(pts, format=fmt, close=closed, dxfattribs=attrs)
    elif typ in ("LAYER", "STYLE", "LTYPE", "BLOCK", "ENDBLK", "SEQEND", "VERTEX", "POLYLINE"):
        notes.append(f"entmake {typ}: accepted, not drawn")
    else:
        notes.append(f"entmake {typ or '?'}: not drawn by lisp-check")


def add_command(msp, args, notes):
    if not args:
        return
    name = str(args[0]).upper().lstrip("_.").lstrip("_")
    a = args[1:]
    pts = [pt(x) for x in a if pt(x)]
    if name == "LINE":
        seq = []
        for x in a:
            if pt(x):
                seq.append(pt(x))
            elif isinstance(x, str) and x.upper() in ("C", "_C"):
                if len(seq) > 2: msp.add_line(seq[-1], seq[0])
            elif x == "" or x is None:
                break
            if len(seq) >= 2 and pt(x):
                msp.add_line(seq[-2], seq[-1])
    elif name in ("PLINE", "POLYLINE"):
        closed = any(isinstance(x, str) and x.upper() in ("C", "_C", "CL", "_CL", "CLOSE") for x in a)
        if len(pts) >= 2:
            msp.add_lwpolyline(pts, close=closed)
        if any(isinstance(x, str) and x.upper().lstrip("_") in ("A", "ARC", "W", "WIDTH", "H", "HALFWIDTH") for x in a):
            notes.append("PLINE options (arc/width) are drawn as straight segments")
    elif name == "CIRCLE" and pts:
        nums = [float(x) for x in a if isinstance(x, (int, float))]
        diam = any(isinstance(x, str) and x.upper().lstrip("_") in ("D", "DIAMETER") for x in a)
        if nums:
            msp.add_circle(pts[0], nums[0] / 2 if diam else nums[0])
        elif len(pts) >= 2:
            msp.add_circle(pts[0], math.dist(pts[0], pts[1]))
    elif name == "ARC" and len(pts) >= 3:
        from ezdxf.math import ConstructionArc
        s0, d0, e0 = pts[0], pts[1], pts[2]
        # ARC start, second, end: pick the direction that passes through the second point
        ccw = ((e0[0] - s0[0]) * (d0[1] - s0[1]) - (e0[1] - s0[1]) * (d0[0] - s0[0])) < 0
        arc = ConstructionArc.from_3p(s0, e0, d0, ccw=ccw)
        arc.add_to_layout(msp)
    elif name in ("RECTANG", "RECTANGLE") and len(pts) >= 2:
        (x1, y1), (x2, y2) = pts[0], pts[1]
        msp.add_lwpolyline([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], close=True)
    elif name in ("POINT",) and pts:
        msp.add_point(pts[0])
    elif name in ("TEXT", "DTEXT") and pts:
        nums = [float(x) for x in a if isinstance(x, (int, float))]
        strs = [x for x in a if isinstance(x, str) and x]
        h = nums[0] if nums else 2.5
        rot = nums[1] if len(nums) > 1 else 0
        msp.add_text(strs[-1] if strs else "", height=h, rotation=rot).set_placement(pts[0])
    elif name in ("LAYER", "-LAYER", "OSNAP", "-OSNAP", "UNDO", "REGEN", "ZOOM", "UCS", "STYLE", "-STYLE",
                  "LINETYPE", "-LINETYPE", "COLOR", "PURGE", "-PURGE", "UNITS", "-UNITS"):
        pass
    else:
        notes.append(f"command {args[0]}: logged, not drawn by lisp-check")


def render(log_lines, out_base, notes):
    import ezdxf
    doc = ezdxf.new("R2018", setup=True)
    msp = doc.modelspace()
    for line in log_lines:
        tag, _, data = line.partition(" ")
        if tag not in ("ENTMAKE", "COMMAND"):
            continue
        try:
            v = read_lisp(data)
            if tag == "ENTMAKE":
                add_entmake(msp, v if isinstance(v, list) else [], notes)
            else:
                add_command(msp, v if isinstance(v, list) else [], notes)
        except Exception as e:  # keep going, report
            notes.append(f"could not draw {tag} {data[:80]}: {e}")
    count = len(msp)
    if count == 0:
        return 0, None, None
    dxf = out_base + ".dxf"
    doc.saveas(dxf)
    png = out_base + ".png"
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from ezdxf.addons.drawing import RenderContext, Frontend
    from ezdxf.addons.drawing.matplotlib import MatplotlibBackend
    from ezdxf.addons.drawing.config import Configuration, BackgroundPolicy, ColorPolicy
    fig = plt.figure(figsize=(8, 8))
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
    cfg = Configuration(background_policy=BackgroundPolicy.WHITE, color_policy=ColorPolicy.BLACK)
    Frontend(RenderContext(doc), MatplotlibBackend(ax), config=cfg).draw_layout(msp, finalize=True)
    fig.savefig(png, dpi=110)
    plt.close(fig)
    return count, dxf, png


# ---------------------------------------------------------------- run
def run_velisp(path, offset, user_lines=10**9):
    env = dict(os.environ, VELISP_ROOT=VELISP)
    p = subprocess.run(["node", os.path.join(VELISP, "src", "main.js"), "--no-dcl", path],
                       capture_output=True, text=True, timeout=60, env=env)
    text = (p.stdout + p.stderr).replace("\r", "")
    def fix(m):
        n = int(m.group(1)) - offset
        if n <= 0:
            return "in lisp-check stubs"
        return f"at line {n}" if n <= user_lines else "in the command call made by lisp-check"
    text = re.sub(r"(?:at )?[^\s()]+\.lsp:(\d+)", fix, text)
    text = re.sub(r"(?<!^)(?<!\n)Error: ", "\nError: ", text)  # program output may precede it on one line
    errors = [l for l in text.splitlines() if l.startswith("Error:")]
    return text, errors


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--run", nargs="*", help="c: commands to run (default: all defined)")
    ap.add_argument("--input", nargs="*", default=[], help="values for getpoint/getreal/... as LISP")
    ap.add_argument("--out", default=None, help="output folder (default: next to the file, lisp-check/)")
    a = ap.parse_args()

    src = open(a.file, encoding="utf-8", errors="replace").read()
    nlines = src.count("\n") + 1
    user = rewrite(src)
    out_dir = a.out or os.path.join(os.path.dirname(os.path.abspath(a.file)), "lisp-check")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(a.file))[0]
    prelude_src = open(os.path.join(HERE, "prelude.lsp"), encoding="utf-8").read()
    cmds = a.run if a.run else c_commands(src)
    cmds = [c if c.lower().startswith("c:") else "c:" + c for c in cmds]
    ok = True

    def build(call, log):
        pre = prelude_src.replace("@LOG@", log.replace("\\", "/")).replace("@INPUTS@", " ".join(a.input))
        offset = pre.count("\n") + 1
        body = pre + "\n" + user + "\n" + (f"\n({call})\n" if call else "\n") + "(close *lc-f*)\n"
        f = tempfile.NamedTemporaryFile("w", suffix=".lsp", delete=False, encoding="utf-8")
        f.write(body); f.close()
        return f.name, offset

    print(f"== lisp-check {a.file}")
    log = os.path.join(out_dir, stem + "-load.log")
    path, off = build(None, log)
    text, errors = run_velisp(path, off, nlines)
    os.unlink(path)
    perr = paren_check(src)
    if perr:
        errors = errors + perr
        text = (text + "\n" + "\n".join(perr)).strip()
    print("-- load:", "OK" if not errors else "ERRORS")
    if text.strip():
        print(text.strip())
    if errors:
        ok = False
    if not cmds:
        print("-- no (defun c:...) commands found; only the load was checked")
    for c in cmds if not errors else []:
        base = os.path.join(out_dir, f"{stem}-{c[2:].lower()}")
        log = base + ".log"
        path, off = build(c, log)
        text, errors = run_velisp(path, off, nlines)
        os.unlink(path)
        print(f"-- run ({c}):", "OK" if not errors else "ERRORS")
        if text.strip():
            print(text.strip())
        if errors:
            ok = False
        lines = open(log, encoding="utf-8").read().splitlines() if os.path.exists(log) else []
        for l in lines:
            if l.split(" ", 1)[0] in ("INPUT", "ALERT", "WARN", "SSGET", "SETVAR", "TBLSEARCH", "ENTMOD", "ENTDEL"):
                print("   ", l)
        notes = []
        count, dxf, png = render(lines, base, notes)
        for n in sorted(set(notes)):
            print("   note:", n)
        print(f"   drawn entities: {count}" + (f"\n   dxf: {dxf}\n   png: {png}" if count else ""))
    print("== RESULT:", "OK" if ok else "ERRORS")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
