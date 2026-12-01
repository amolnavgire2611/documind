# Author: Amol Navgire
#!/usr/bin/env python3
"""Create synthetic, non-confidential document samples for browser UAT."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path


CONTENT = (
    "Synthetic DocuMind UAT invoice. Marker UAT_EVIDENCE_MARKER. "
    "Supplier Juniper Fixtures Ltd. Invoice number UAT-INV-4481. "
    "Total amount 1248.50 USD. Due date 2026-12-15. "
    "Purchase order PO-UAT-1008. This sample contains no customer data."
)


def write_pdf(path: Path) -> None:
    text = CONTENT.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = (
        "BT /F1 12 Tf 50 750 Td "
        "(Synthetic DocuMind UAT invoice) Tj 0 -24 Td "
        "(Marker UAT_EVIDENCE_MARKER) Tj 0 -24 Td "
        "(Supplier Juniper Fixtures Ltd) Tj 0 -24 Td "
        "(Invoice UAT-INV-4481; total 1248.50 USD) Tj 0 -24 Td "
        "(Due date 2026-12-15; purchase order PO-UAT-1008) Tj 0 -24 Td "
        f"({text}) Tj ET"
    ).encode("ascii")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{index} 0 obj\n".encode())
        output.extend(obj)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n".encode())
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF\n".encode()
    )
    path.write_bytes(output)


def write_docx(path: Path) -> None:
    paragraphs = [
        "Synthetic DocuMind UAT invoice",
        "Marker UAT_EVIDENCE_MARKER",
        "Supplier Juniper Fixtures Ltd",
        "Invoice UAT-INV-4481; total 1248.50 USD",
        "Due date 2026-12-15; purchase order PO-UAT-1008",
        CONTENT,
    ]
    body = "".join(
        f"<w:p><w:r><w:t xml:space=\"preserve\">{line}</w:t></w:r></w:p>"
        for line in paragraphs
    )
    entries = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            "</Relationships>"
        ),
        "word/document.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body>{body}<w:sectPr/></w:body></w:document>"
        ),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, contents in entries.items():
            archive.writestr(name, contents)


def write_xlsx(path: Path) -> None:
    rows = [
        ["Field", "Value"],
        ["Marker", "UAT_EVIDENCE_MARKER"],
        ["Supplier", "Juniper Fixtures Ltd"],
        ["Invoice", "UAT-INV-4481"],
        ["Total", "1248.50 USD"],
        ["Due date", "2026-12-15"],
        ["Purchase order", "PO-UAT-1008"],
    ]
    sheet_rows = []
    for row_index, row in enumerate(rows, start=1):
        cells = []
        for col_index, value in enumerate(row):
            column = chr(ord("A") + col_index)
            cells.append(
                f'<c r="{column}{row_index}" t="inlineStr"><is><t>{value}</t></is></c>'
            )
        sheet_rows.append(f'<row r="{row_index}">{"".join(cells)}</row>')
    entries = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"
        ),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Invoice" sheetId="1" r:id="rId1"/></sheets></workbook>'
        ),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            "</Relationships>"
        ),
        "xl/worksheets/sheet1.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
        ),
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, contents in entries.items():
            archive.writestr(name, contents)


def write_pptx(path: Path) -> None:
    text_runs = [
        "Synthetic DocuMind UAT invoice",
        "Marker UAT_EVIDENCE_MARKER",
        "Supplier Juniper Fixtures Ltd",
        "Invoice UAT-INV-4481; total 1248.50 USD",
        "Due date 2026-12-15; purchase order PO-UAT-1008",
    ]
    shapes = []
    for index, text in enumerate(text_runs, start=2):
        shapes.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{index}" name="Text {index}"/>'
            "<p:cNvSpPr/><p:nvPr/></p:nvSpPr><p:spPr/>"
            "<p:txBody><a:bodyPr/><a:lstStyle/><a:p>"
            f"<a:r><a:rPr lang=\"en-US\"/><a:t>{text}</a:t></a:r>"
            "<a:endParaRPr lang=\"en-US\"/></a:p></p:txBody></p:sp>"
        )
    slide = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<p:sld xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
        '<p:cSld><p:spTree><p:nvGrpSpPr><p:cNvPr id="1" name=""/>'
        "<p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr/>"
        f'{"".join(shapes)}</p:spTree></p:cSld><p:clrMapOvr>'
        "<a:masterClrMapping/></p:clrMapOvr></p:sld>"
    )
    entries = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/presentation.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            "</Types>"
        ),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="ppt/presentation.xml"/>'
            "</Relationships>"
        ),
        "ppt/presentation.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<p:presentation xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main">'
            '<p:sldIdLst><p:sldId id="256" r:id="rId1"/></p:sldIdLst></p:presentation>'
        ),
        "ppt/_rels/presentation.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
            "</Relationships>"
        ),
        "ppt/slides/slide1.xml": slide,
    }
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, contents in entries.items():
            archive.writestr(name, contents)


def main() -> None:
    output_dir = Path(sys.argv[1]).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "uat-invoice.pdf").write_bytes(b"")
    write_pdf(output_dir / "uat-invoice.pdf")
    write_docx(output_dir / "uat-invoice.docx")
    write_xlsx(output_dir / "uat-invoice.xlsx")
    (output_dir / "uat-invoice.csv").write_text(
        "field,value\n"
        "marker,UAT_EVIDENCE_MARKER\n"
        "supplier,Juniper Fixtures Ltd\n"
        "invoice,UAT-INV-4481\n"
        "total,1248.50 USD\n"
        "due_date,2026-12-15\n"
        "purchase_order,PO-UAT-1008\n",
        encoding="utf-8",
    )
    write_pptx(output_dir / "uat-invoice.pptx")
    (output_dir / "invalid-upload.exe").write_bytes(b"synthetic invalid file")
    print(f"Created five synthetic document formats in {output_dir}")


if __name__ == "__main__":
    main()
