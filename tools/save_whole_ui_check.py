"""(1.79.3, from the DEV 1.88.15) The app side of «Salva nella libreria» with a piece of a model selected (the engine side
is save_whole_model_check.py). Reads the sources of the app (the C# is not run here): the whole model of the selected
piece is proposed, with its name; the window has «Salva solo il pezzo selezionato» (off), and only then the piece is
saved; «piece» goes to the engine; the words in English. Prints SAVEWHOLEUI_OK or SAVEWHOLEUI_FAIL <why>."""
import os
import sys

app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
bad = []
ol = open(os.path.join(app, "MainWindow.ObjectLibrary.cs"), encoding="utf-8").read()
lf = open(os.path.join(app, "MainWindow.LibraryFolders.cs"), encoding="utf-8").read()
en = open(os.path.join(app, "L.En.cs"), encoding="utf-8").read()
body = ol[ol.find("async Task SaveSelectionToLibrary"):][:5000]
for what, needle, src in (("the whole model of the piece is not proposed", "var whole = ids.Select(ModelRootOf).Distinct().ToList();", body),
                          ("the window is not asked about the piece", "SaveToLibraryDialog.AskModel(", body),
                          ("the piece alone is not saved when asked", "if (ans.Value.pieceOnly) ids = pieces;", body),
                          ("the engine is not told", '["piece"] = ans.Value.pieceOnly', body),
                          ("no «Salva solo il pezzo selezionato» in the window", 'L.F("Salva solo il pezzo selezionato («{0}»)", pieceName), IsChecked = false', lf),
                          ("the window does not say what it chose", "d._pieceOnly?.IsChecked == true", lf)):
    if needle not in src:
        bad.append(what)
for t in ("Salva solo il pezzo selezionato («{0}»)",):
    if f'["{t}"]' not in en:
        bad.append(f"no English for «{t}»")
print("SAVEWHOLEUI_FAIL " + "; ".join(bad) if bad else "SAVEWHOLEUI_OK a piece selected proposes its whole model; the piece alone only when asked")
sys.exit(1 if bad else 0)
