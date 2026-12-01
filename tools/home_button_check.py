"""The «Home» button of the top bar (Luca: «aggiungi prima del pulsante new il pulsante Home che … esegue example scene
aprendo la barra sotto con le icone e dal menu apri togli la riga di menu example scene»).
Reads the sources of the app (the C# is not run here): the button is the first of the file group, before «Nuovo», it
opens the start box of the library (ShowLibraryTab("story")); the File menu no longer has «Scena di esempio».
    python tools/home_button_check.py        -> HOMEBUTTON_OK / HOMEBUTTON_FAIL <why>"""
import os
import re
import sys

app = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "app", "Simpler")
bad = []
main = open(os.path.join(app, "MainWindow.cs"), encoding="utf-8").read()
menu = open(os.path.join(app, "MainWindow.FileMenu.cs"), encoding="utf-8").read()
theme = open(os.path.join(app, "Theme.cs"), encoding="utf-8").read()
home = main.find("HeaderButton(Icons.Home")
new = main.find("HeaderButton(Icons.New")
if home < 0:
    bad.append("no Home button in the top bar")
elif new < 0 or home > new:
    bad.append("the Home button is not before «Nuovo»")
else:
    line = main[home:main.find("\n", home)]
    if 'ShowLibraryTab("story")' not in line:
        bad.append("the Home button does not open the start box of the library")
if "Geometry Home" not in theme:
    bad.append("no Home icon")
if re.search(r'Item\(L\.T\("Scena di esempio"\)', menu):
    bad.append("the File menu still has «Scena di esempio»")
print("HOMEBUTTON_FAIL " + "; ".join(bad) if bad else "HOMEBUTTON_OK the Home button opens the start box; the File menu has no «Scena di esempio»")
sys.exit(1 if bad else 0)
