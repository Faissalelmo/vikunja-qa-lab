"""Removes the computer name and the local folder path from a JUnit file, so it can be committed."""
import pathlib
import re
import sys

root = str(pathlib.Path(__file__).resolve().parent.parent)
for name in sys.argv[1:]:
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    s = re.sub(r'hostname="[^"]*"', 'hostname="local"', s)
    s = s.replace(root + "\\", "").replace(root.replace("\\", "/") + "/", "")
    p.write_text(s, encoding="utf-8")
