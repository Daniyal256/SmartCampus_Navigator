"""Collect only the final IEEE paper and its existing inputs into a flat ZIP."""
import re
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

report = Path(__file__).resolve().parent
root = report.parent
results = root / "results"
assets = [results / "charts", results / "graphs", root / "docs/screenshots/phase5",
          root / "docs/renders/final-refinement"]
main = report / "main.tex"
source = main.read_text(encoding="utf-8")
files = [main, results / "algorithm_comparison.tex", results / "report_macros.tex"]
for name in re.search(r"\\bibliography\{([^}]+)\}", source)[1].split(","):
    files.append(report / (name + ".bib"))
for image in sorted(set(re.findall(r"\{([\w-]+\.png)\}", source))):
    files.append(next(folder / image for folder in assets if (folder / image).is_file()))
archive = root / "outputs/Smart_Campus_Navigator_Overleaf.zip"
archive.parent.mkdir(exist_ok=True)
with ZipFile(archive, "w", ZIP_DEFLATED) as package:
    for path in files:
        package.write(path, path.name)
print(archive, len(files), "files")
