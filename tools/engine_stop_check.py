"""(1.88.9 / 1.79.3) Esc while the engine works. Before: the app counted from the first of a chain of short requests,
called a working engine «not responding» after a few seconds, killed it on «Sì», and then said it had probably run out
of memory - Simpler started again and the unsaved work was lost.
Now (MainWindow.EngineStopVerdict, compiled and run here with dotnet): idle or under 4 s -> nothing; requests of a few
seconds one after the other for minutes -> nothing stopped (one open for 30 s: «working and responding»); ONE request open for over a
minute -> the stop is offered. And the source: the engine is killed only after «Sì» to that question, and when the
user stopped it the message says so (no memory).
    python tools/engine_stop_check.py        -> ENGINESTOP_OK / ENGINESTOP_FAIL <why>"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
src = open(os.path.join(app, "MainWindow.cs"), encoding="utf-8").read()
bad = []


def block(text, start):
    """The method that starts at `start`, braces balanced."""
    i = text.find("{", start)
    depth = 0
    for k in range(i, len(text)):
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        if depth == 0:
            return text[start:k + 1]
    return ""


m = re.search(r"static int EngineStopVerdict\(", src)
c = re.search(r"const double EngineStuckSeconds\s*=\s*[^;]+;", src)
if not m or not c:
    bad.append("no EngineStopVerdict in MainWindow.cs: Esc still decides from the first request of a chain")
else:
    verdict = block(src, m.start())
    prog = """using System; using System.Collections.Generic; using System.Linq;
static class T {
    %s
    %s
    static void Main() {
        var now = new DateTime(2026, 12, 2, 23, 27, 22, DateTimeKind.Utc);
        double s;
        // the case of the log: 244 s of short requests one after the other, the open ones started 2 s ago
        Console.WriteLine("chain " + EngineStopVerdict(2, false, new List<DateTime> { now.AddSeconds(-2), now.AddSeconds(-1) }, now, out s));
        Console.WriteLine("stuck " + EngineStopVerdict(1, false, new List<DateTime> { now.AddSeconds(-75) }, now, out s));
        Console.WriteLine("idle " + EngineStopVerdict(0, false, new List<DateTime>(), now, out s));
        Console.WriteLine("short " + EngineStopVerdict(1, false, new List<DateTime> { now.AddSeconds(-2) }, now, out s));
        Console.WriteLine("dead " + EngineStopVerdict(1, true, new List<DateTime> { now.AddSeconds(-300) }, now, out s));
        Console.WriteLine("working " + EngineStopVerdict(1, false, new List<DateTime> { now.AddSeconds(-30) }, now, out s));
    }
}""" % (c.group(0), verdict)
    work = tempfile.mkdtemp(prefix="enginestop_")
    try:
        with open(os.path.join(work, "t.csproj"), "w") as f:
            f.write('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net8.0</TargetFramework>'
                    '<Nullable>enable</Nullable><ImplicitUsings>disable</ImplicitUsings></PropertyGroup></Project>')
        with open(os.path.join(work, "Program.cs"), "w", encoding="utf-8") as f:
            f.write(prog)
        cmd = ["dotnet", "run", "--project", work]
        proj = os.environ.get("ENGINESTOP_PROJECT")    # (a restored net8.0 Exe project to build in, when NuGet is not reachable)
        if proj:
            shutil.copy(os.path.join(work, "Program.cs"), os.path.join(proj, "Program.cs"))
            cmd = ["dotnet", "run", "--no-restore", "--project", proj]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        out = dict(line.split(" ", 1) for line in r.stdout.splitlines() if " " in line)
        want = {"chain": "0", "stuck": "2", "idle": "0", "short": "0", "dead": "0", "working": "1"}
        if r.returncode != 0 or not out:
            bad.append("EngineStopVerdict does not compile or run: " + (r.stdout + r.stderr)[-400:])
        for k, v in want.items():
            if out.get(k, "").strip() != v:
                bad.append(f"{k}: {out.get(k, '?').strip()} instead of {v}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
o = src.find("bool OfferEngineStop()")
offer = block(src, o) if o >= 0 else ""
if "EngineStopVerdict(" not in offer:
    bad.append("OfferEngineStop does not use EngineStopVerdict")
k, y = offer.find("_host.Kill()"), offer.find("MessageBoxResult.Yes")
if k >= 0 and (y < 0 or k < y or "== 1" not in offer):
    bad.append("the engine can be killed without the question, or while it works")
d = src.find("void OnEngineDied()")
died = block(src, d) if d >= 0 else ""
i_user, i_mem = died.find("_engineStoppedByUser"), died.find("più memoria")
if i_user < 0 or "Hai fermato il motore" not in died or (i_mem >= 0 and i_mem < i_user):
    bad.append("stopped by the user, the message still talks of memory")
print("ENGINESTOP_FAIL " + "; ".join(bad) if bad else "ENGINESTOP_OK Esc stops nothing while the engine responds; one request stuck over a minute: the question; stopped by you: the message says so")
sys.exit(1 if bad else 0)
