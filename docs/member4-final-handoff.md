# Member 4 handover to Daniyal Haider

Abdul Moeed Raza Kazmi (241920) · G-01 · 21 December 2026
Branch `feature/3d-application`. Daniyal owns final integration.

## Delivered

Member 4 integrated the Streamlit planner, five-algorithm live comparison,
saved benchmark dashboard, 2D fallback, traced route geometry, E63 correction,
procedural Blender model, textured Three.js viewer, tests and final report.
The [approved 10-page PDF](../report/Smart_Campus_Navigator_Report.pdf)
and [IEEE source](../report/main.tex) are in `report/`.

## Review before integration

1. Fetch the published branch and compare its tip and diff with your intended
   base. Check the earlier member commits in its ancestry before deciding how
   to integrate. Preserve their history. Member 4 has performed no final merge.
2. In a clean checkout use Python 3.12 from the repository root in PowerShell.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[test,eval,ui]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m streamlit run app.py
```

3. Check Main Entrance to Central Library with A* (77.244 m). For Futsal
   Ground to C Block expect 57.544 m, then 108.679 m with E63 closed and
   57.544 m after reopening. Check the 2D alternative and both comparison views.
4. Keep the E-9 CSV bundle, 90 saved benchmark records, report inputs and
   viewer assets together. Review the PDF and [compliance checks](final-compliance.md)
   before your own integration. The final Member 4 run passed 164 tests
   and 6,188 subtests. Streamlit startup and all four costs were verified.

## Assets and limitations

Keep `blender/e9_campus.blend`, `blender/e9_campus.glb` and
`blender/e9_campus_mesh.json`. The runtime uses the GLB and
`frontend/viewer/public/` locally. No Blender, Node.js or CDN is needed.
Use WebGL 2 or switch to the 2D graph. Python supplies route costs and
ordered traces. The model uses the N01 origin and maps east, north, up
to east, up, minus north.

This simulation has 25 destinations, 24 junctions, 63 two-way links and
228 trace samples. Keep the 13 outline warnings. E63 existence was reported
by a campus user. Alignment, lengths and accessibility await field checks.
Avoiding stairs cannot certify step-free access. Some architecture is illustrative.

Retain the Three.js MIT notice, [Poly Haven CC0 credits](../blender/materials/manifest.json),
OpenStreetMap contributor attribution (ODbL 1.0) and Google Open Buildings
credits (CC BY 4.0 with modified Copernicus Sentinel-2 data). Keep local
satellite reference imagery outside publication. See the [Member 4 notes](member4-application.md)
for licensing, build instructions and ChatGPT/Codex assistance disclosure.
