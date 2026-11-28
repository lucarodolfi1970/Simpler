# The icons of Theme.cs (plain Python; Blender's one does too):  python tools\icons_check.py [folder of the app sources]
#  1. every path G("...") must be read by WPF (Geometry.Parse): a wrong one stops the app at its start
#  2. the icon of the pivot placed by hand has no arrows (no slanted stroke): arrows read as "move the object"
#  3. the move-and-rotate tool of the toolbar uses its own icon (MoveRotate: the three arrows of the gizmo)
# Prints ICONS_OK or ICONS_FAIL with the reason.
import os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[-1] if len(sys.argv) > 1 and os.path.isdir(sys.argv[-1]) else os.path.join(here, "..", "app", "Simpler")   # (run by Blender too)
NUM = re.compile(r"[ ,\t]*([+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)")
NEED = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)


def segments(d):
    """The path as WPF reads it: [(command, [numbers])], absolute commands and coordinates. Raises on what it refuses."""
    out, i, cur, start, cmd = [], 0, (0.0, 0.0), (0.0, 0.0), None
    d = d.strip()
    if d[:2] in ("F0", "F1"):
        d = d[2:]
    while True:
        while i < len(d) and d[i] in " ,\t":
            i += 1
        if i >= len(d):
            break
        if d[i].isalpha():
            cmd = d[i]; i += 1
            if cmd.upper() not in NEED:
                raise ValueError("command «%s»" % cmd)
            if cmd.upper() == "Z":
                out.append(("Z", [])); cur = start; continue
        elif cmd is None or cmd.upper() == "Z":
            raise ValueError("numbers without a command at %d" % i)
        if not out and cmd.upper() != "M":
            raise ValueError("does not begin with M")
        n, vals = NEED[cmd.upper()], []
        for k in range(n):
            if cmd.upper() == "A" and k in (3, 4):            # (the two flags of an arc: one digit, 0 or 1)
                m = re.compile(r"[ ,\t]*([01])").match(d, i)
            else:
                m = NUM.match(d, i)
            if not m:
                raise ValueError("«%s» wants %d numbers, at %d: …%s" % (cmd, n, i, d[max(0, i - 12):i + 6]))
            vals.append(float(m.group(1))); i = m.end()
        rel, C = cmd.islower(), cmd.upper()
        if C == "H":
            p = (vals[0] + (cur[0] if rel else 0), cur[1]); C, vals = "L", list(p)
        elif C == "V":
            p = (cur[0], vals[0] + (cur[1] if rel else 0)); C, vals = "L", list(p)
        else:
            if rel:
                for k in range(len(vals)):
                    if C == "A" and k < 5:
                        continue
                    vals[k] += cur[(k - (5 if C == "A" else 0)) % 2]
            p = (vals[-2], vals[-1])
        out.append((C, [cur[0], cur[1]] + vals))
        if C == "M":
            start = p; cmd = "l" if rel else "L"              # (after a move, more pairs are lines)
        cur = p
    return out


def main():
    text = open(os.path.join(src, "Theme.cs"), encoding="utf-8").read()
    icons = dict(re.findall(r'public static readonly Geometry (\w+) = G\("([^"]*)"\)', text))
    bad = []
    if len(icons) < 50:
        bad.append("only %d icons read from Theme.cs" % len(icons))
    for name, d in icons.items():
        try:
            if not segments(d):
                raise ValueError("empty")
        except ValueError as e:
            bad.append("icon %s: WPF does not read it (%s)" % (name, e))
    if "Pivot" not in icons:
        bad.append("no icon Pivot")
    elif not any("Pivot" in b for b in bad):
        slanted = [s for c, s in segments(icons["Pivot"]) if c == "L" and abs(s[0] - s[2]) > 0.05 and abs(s[1] - s[3]) > 0.05]
        if slanted:
            bad.append("icon Pivot: %d slanted strokes, it looks like arrows (move), not like a point" % len(slanted))
    if "MoveRotate" not in icons:
        bad.append("no icon MoveRotate")
    main_cs = open(os.path.join(src, "MainWindow.cs"), encoding="utf-8").read()
    if not re.search(r'Theme\.Icon\(Icons\.MoveRotate, null, 17\), L\.T\("Sposta e ruota', main_cs):
        bad.append("the move-and-rotate tool of the toolbar does not use Icons.MoveRotate")
    print("ICONS_FAIL: " + "; ".join(bad) if bad else "ICONS_OK: %d icons read, pivot without arrows, toolbar with the three arrows" % len(icons))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
