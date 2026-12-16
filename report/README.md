# Member 1 report contribution

This folder supplies Member 1's LaTeX sections for the team IEEE conference report.
It is not the full 8–15-page team submission and contains no invented benchmark
results, measured campus claims or work attributed to another member.

- `member1-sections.tex`: related work, AI methodology, backend implementation,
  correctness verification, evaluation boundaries and ethics/contribution text.
- `member1-shared-drafts.tex`: draft abstract/conclusion contributions for Members
  1 and 4 to reconcile with actual final team results.
- `member1-references.bib`: checked bibliographic records for Russell/Norvig,
  Dijkstra, Hart/Nilsson/Raphael, Python and Pytest. Source links are in the BibTeX entries.
- `member1-preview.tex`: standalone IEEE-style wrapper for reviewing the sections.

Upload these files to Overleaf together. Set member1-preview.tex as the main file
for a preview. For the combined report, reuse the section inputs/macros, merge the
bibliography keys, and let Member 4 own final IEEE formatting. Reconcile overlapping
sections and shared ethics text rather than duplicating them in the final paper.

The original papers and book are background references, not sources for invented
campus data. Review the cited material before the viva. The backend's heuristic
argument is explained against its actual edge-distance validation contract.
AI assistance is disclosed; contribution claims must reflect genuine commits.

Readiness before final submission remains conditional on Member 2's measured
campus data, Member 3's actual experiments, Member 4's independent model/frontend
integration, and the team's final report review. Replace the clearly stated
pending-work discussion only after those checks are complete.

Local preview (requires a LaTeX installation with IEEEtran):

```sh
cd report
tectonic member1-preview.tex
```

The generated PDF/build files are excluded from Git. The source files belong to
Member 1's report chunk; the user handles commits, pushes and the eventual merge.
