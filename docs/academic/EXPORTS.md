# Academic exports

- [Final project report PDF](exports/Final_Project_Report.pdf)
- [Faculty presentation PPTX](exports/Faculty_Presentation.pptx)

The [report Markdown](FINAL_PROJECT_REPORT.md), [presentation outline](PRESENTATION_OUTLINE.md) and [Mermaid sources](diagrams/) are editable. The deck includes presenter notes. The PDF includes the seven rendered diagrams.

From the repository root on Ubuntu, with Chromium, Pandoc and Node.js installed:

```bash
deps=$(mktemp -d)
npm --cache "$deps/cache" install --prefix "$deps" \
  mermaid@11.17.2 playwright@1.62.1 pptxgenjs@4.0.1
NODE_PATH="$deps/node_modules" CHROMIUM_PATH=/usr/bin/chromium \
  node docs/academic/export.cjs
python3 docs/academic/check_evidence.py
```

The exporter was exercised with Pandoc 3.1.11.1 and Chromium 156. The recorded PDF can be reopened using Poppler or a browser. The PowerPoint package can be reviewed in PowerPoint, LibreOffice or with `python-pptx`. The publication metadata still needs the student's full name, institution and submission term before institutional submission.
