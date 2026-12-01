# Author: Amol Navgire
import csv
import fitz
import io
import posixpath
import re
import os
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
import logging
from html.parser import HTMLParser
from app.core.config import get_settings

try:
    import pytesseract
    from PIL import Image
    TESSERACT_AVAILABLE = True
except ImportError:
    TESSERACT_AVAILABLE = False

logger = logging.getLogger("documind.pdf")

MAX_ARCHIVE_ENTRIES = 10_000
MAX_ARCHIVE_MEMBER_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_TOTAL_BYTES = 250 * 1024 * 1024
MAX_ARCHIVE_COMPRESSION_RATIO = 200
MAX_TABULAR_ROWS = 50_000
MAX_EXTRACTED_TEXT_CHARS = 20_000_000


def normalize_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def _validate_archive(archive: zipfile.ZipFile) -> set[str]:
    infos = archive.infolist()
    if len(infos) > MAX_ARCHIVE_ENTRIES:
        raise ValueError("Office document contains too many package entries")
    total_size = 0
    names: set[str] = set()
    for info in infos:
        name = info.filename.replace("\\", "/")
        if name.startswith("/") or ".." in name.split("/"):
            raise ValueError("Office document contains an unsafe package path")
        if name in names:
            raise ValueError("Office document contains duplicate package entries")
        names.add(name)
        if info.is_dir():
            continue
        total_size += info.file_size
        if info.file_size > MAX_ARCHIVE_MEMBER_BYTES:
            raise ValueError("Office document content exceeds the processing limit")
        if info.compress_size and info.file_size / info.compress_size > MAX_ARCHIVE_COMPRESSION_RATIO:
            raise ValueError("Office document compression ratio exceeds the processing limit")
    if total_size > MAX_ARCHIVE_TOTAL_BYTES:
        raise ValueError("Office document package exceeds the processing limit")
    return names


def validate_office_package(content: bytes, required_member: str) -> None:
    """Validate an OOXML ZIP package before it is accepted for background work."""
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            names = _validate_archive(archive)
            if required_member not in names:
                raise ValueError("Invalid Office document package")
    except (zipfile.BadZipFile, OSError) as exc:
        raise ValueError("Invalid Office document package") from exc


def _read_archive_member(archive: zipfile.ZipFile, name: str) -> bytes:
    try:
        info = archive.getinfo(name)
    except KeyError as exc:
        raise ValueError("Office document is missing required content") from exc
    if info.file_size > MAX_ARCHIVE_MEMBER_BYTES:
        raise ValueError("Office document content exceeds the processing limit")
    if info.compress_size and info.file_size / info.compress_size > MAX_ARCHIVE_COMPRESSION_RATIO:
        raise ValueError("Office document compression ratio exceeds the processing limit")
    content = archive.read(info)
    if len(content) != info.file_size:
        raise ValueError("Office document package is incomplete")
    return content


def _parse_xml(content: bytes) -> ET.Element:
    try:
        return ET.fromstring(content)
    except ET.ParseError as exc:
        raise ValueError("Office document contains invalid XML") from exc


def _resolve_package_target(base: str, target: str) -> str:
    target = target.replace("\\", "/")
    resolved = posixpath.normpath(target.lstrip("/") if target.startswith("/") else posixpath.join(base, target))
    if resolved == ".." or resolved.startswith("../") or resolved.startswith("/"):
        raise ValueError("Office document contains an unsafe relationship path")
    return resolved


def _relationship_targets(archive: zipfile.ZipFile, relationship_path: str, base: str) -> dict[str, str]:
    root = _parse_xml(_read_archive_member(archive, relationship_path))
    relationships: dict[str, str] = {}
    for relation in root:
        if relation.attrib.get("TargetMode") == "External":
            continue
        relation_id = relation.attrib.get("Id")
        target = relation.attrib.get("Target")
        if relation_id and target:
            relationships[relation_id] = _resolve_package_target(base, target)
    return relationships


def _extract_csv(path: str) -> tuple[list[dict], dict, int]:
    text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    if len(text) > MAX_EXTRACTED_TEXT_CHARS:
        raise ValueError("CSV text exceeds the processing limit")
    try:
        dialect = csv.Sniffer().sniff(text[:8192], delimiters=",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows: list[str] = []
    try:
        for index, row in enumerate(csv.reader(io.StringIO(text), dialect), start=1):
            if index > MAX_TABULAR_ROWS:
                raise ValueError("CSV contains too many rows")
            if len(row) > 5_000:
                raise ValueError("CSV contains too many columns")
            rows.append(" | ".join(cell.strip() for cell in row))
    except csv.Error as exc:
        raise ValueError("CSV content is malformed") from exc
    extracted = normalize_text("\n".join(rows))
    return [{"page_number": 1, "text": extracted}], {"format": "csv", "rows": len(rows)}, 1


def _extract_xlsx(path: str) -> tuple[list[dict], dict, int]:
    main_ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
    relation_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    with zipfile.ZipFile(path) as archive:
        names = _validate_archive(archive)
        if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
            raise ValueError("Invalid XLSX workbook package")
        workbook = _parse_xml(_read_archive_member(archive, "xl/workbook.xml"))
        targets = _relationship_targets(archive, "xl/_rels/workbook.xml.rels", "xl")
        shared_strings: list[str] = []
        if "xl/sharedStrings.xml" in names:
            shared_root = _parse_xml(_read_archive_member(archive, "xl/sharedStrings.xml"))
            for item in shared_root.findall(f"{main_ns}si"):
                shared_strings.append("".join(node.text or "" for node in item.iter(f"{main_ns}t")))

        sheet_nodes = workbook.findall(f"{main_ns}sheets/{main_ns}sheet")
        max_pages = get_settings().max_document_pages
        if len(sheet_nodes) > max_pages:
            raise ValueError(f"Workbook exceeds the {max_pages}-sheet limit")
        pages: list[dict] = []
        total_chars = 0
        for page_number, sheet in enumerate(sheet_nodes, start=1):
            sheet_name = sheet.attrib.get("name", f"Sheet {page_number}")
            relation_id = sheet.attrib.get(f"{relation_ns}id")
            target = targets.get(relation_id or "")
            if not target or target not in names:
                raise ValueError("Workbook references an unavailable worksheet")
            worksheet = _parse_xml(_read_archive_member(archive, target))
            lines = [f"Worksheet: {sheet_name}"]
            row_count = 0
            for row in worksheet.iter(f"{main_ns}row"):
                row_count += 1
                if row_count > MAX_TABULAR_ROWS:
                    raise ValueError("Worksheet contains too many rows")
                cells: dict[int, str] = {}
                for cell in row.findall(f"{main_ns}c"):
                    reference = cell.attrib.get("r", "")
                    column_letters = re.match(r"[A-Za-z]+", reference)
                    if not column_letters:
                        continue
                    column_index = 0
                    for char in column_letters.group(0).upper():
                        column_index = column_index * 26 + ord(char) - ord("A") + 1
                    if column_index > 5_000:
                        raise ValueError("Worksheet contains too many columns")
                    value_node = cell.find(f"{main_ns}v")
                    cell_type = cell.attrib.get("t")
                    if cell_type == "inlineStr":
                        value = "".join(node.text or "" for node in cell.iter(f"{main_ns}t"))
                    elif value_node is None or value_node.text is None:
                        value = ""
                    elif cell_type == "s":
                        try:
                            value = shared_strings[int(value_node.text)]
                        except (ValueError, IndexError) as exc:
                            raise ValueError("Workbook contains an invalid shared-string reference") from exc
                    else:
                        value = value_node.text
                    cells[column_index] = value.strip()
                if cells:
                    last_column = max(cells)
                    lines.append(" | ".join(cells.get(index, "") for index in range(1, last_column + 1)))
            sheet_text = normalize_text("\n".join(lines))
            total_chars += len(sheet_text)
            if total_chars > MAX_EXTRACTED_TEXT_CHARS:
                raise ValueError("Workbook text exceeds the processing limit")
            pages.append({"page_number": page_number, "text": sheet_text})
    return pages, {"format": "xlsx", "sheets": [node.attrib.get("name", f"Sheet {i}") for i, node in enumerate(sheet_nodes, 1)]}, len(pages)


def _extract_pptx(path: str) -> tuple[list[dict], dict, int]:
    presentation_ns = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
    relation_ns = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
    drawing_ns = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
    with zipfile.ZipFile(path) as archive:
        names = _validate_archive(archive)
        presentation_path = "ppt/presentation.xml"
        relations_path = "ppt/_rels/presentation.xml.rels"
        if presentation_path not in names or relations_path not in names:
            raise ValueError("Invalid PowerPoint presentation package")
        presentation = _parse_xml(_read_archive_member(archive, presentation_path))
        targets = _relationship_targets(archive, relations_path, "ppt")
        slide_nodes = presentation.findall(f"{presentation_ns}sldIdLst/{presentation_ns}sldId")
        max_pages = get_settings().max_document_pages
        if len(slide_nodes) > max_pages:
            raise ValueError(f"Presentation exceeds the {max_pages}-slide limit")
        pages: list[dict] = []
        total_chars = 0
        for page_number, slide in enumerate(slide_nodes, start=1):
            target = targets.get(slide.attrib.get(f"{relation_ns}id", ""))
            if not target or target not in names or not target.startswith("ppt/slides/"):
                raise ValueError("Presentation references an unavailable slide")
            slide_root = _parse_xml(_read_archive_member(archive, target))
            slide_text = normalize_text("\n".join(node.text or "" for node in slide_root.iter(f"{drawing_ns}t")))
            total_chars += len(slide_text)
            if total_chars > MAX_EXTRACTED_TEXT_CHARS:
                raise ValueError("Presentation text exceeds the processing limit")
            pages.append({"page_number": page_number, "text": slide_text})
    return pages, {"format": "pptx", "slides": len(pages)}, len(pages)


class _VisibleHTMLText(HTMLParser):
    _ignored = {"script", "style", "template", "noscript"}
    _block = {"address", "article", "br", "div", "footer", "h1", "h2", "h3", "h4", "header", "li", "main", "p", "section", "table", "tr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.ignored_stack: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        if self.ignored_stack:
            if tag in self._ignored:
                self.ignored_stack.append(tag)
            return
        if tag in self._ignored:
            self.ignored_stack.append(tag)
        elif tag in self._block:
            self.parts.append("\n")

    def handle_endtag(self, tag: str):
        if self.ignored_stack:
            for index in range(len(self.ignored_stack) - 1, -1, -1):
                if self.ignored_stack[index] == tag:
                    del self.ignored_stack[index:]
                    break
            return
        if tag in self._block:
            self.parts.append("\n")

    def handle_data(self, data: str):
        if not self.ignored_stack:
            self.parts.append(data)


def detect_scanned_pdf(path: str) -> bool:
    """Detect if a PDF is scanned (has no extractable text)."""
    try:
        with fitz.open(path) as pdf:
            for page in pdf:
                text = page.get_text("text")
                if text.strip():
                    return False
        return True
    except Exception:
        logger.exception("PDF scan detection failed")
        return True


def extract_document(path: str, mime_type: str = "") -> tuple[list[dict], dict, int]:
    suffix = Path(path).suffix.lower()

    if suffix == ".txt" or mime_type == "text/plain":
        text = normalize_text(Path(path).read_text(encoding="utf-8", errors="replace"))
        return ([{"page_number": 1, "text": text}] if text else []), {}, 1

    if suffix == ".docx" or mime_type in (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ):
        text_parts: list[str] = []
        with zipfile.ZipFile(path) as archive:
            _validate_archive(archive)
            root = _parse_xml(_read_archive_member(archive, "word/document.xml"))
            namespace = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            for paragraph in root.findall(".//w:p", namespace):
                text = normalize_text("".join(node.text or "" for node in paragraph.findall(".//w:t", namespace)))
                if text:
                    text_parts.append(text)
        text = normalize_text("\n\n".join(text_parts))
        return ([{"page_number": 1, "text": text}] if text else []), {}, 1

    if suffix in {".md", ".markdown"} or mime_type == "text/markdown":
        text = normalize_text(Path(path).read_text(encoding="utf-8-sig", errors="replace"))
        if len(text) > MAX_EXTRACTED_TEXT_CHARS:
            raise ValueError("Document text exceeds the processing limit")
        return ([{"page_number": 1, "text": text}] if text else []), {"format": "markdown"}, 1

    if suffix in {".html", ".htm"} or mime_type == "text/html":
        source = Path(path).read_text(encoding="utf-8-sig", errors="replace")
        if len(source) > MAX_EXTRACTED_TEXT_CHARS:
            raise ValueError("HTML document exceeds the processing limit")
        parser = _VisibleHTMLText()
        parser.feed(source)
        parser.close()
        text = normalize_text("".join(parser.parts))
        return ([{"page_number": 1, "text": text}] if text else []), {"format": "html"}, 1

    if suffix == ".csv" or mime_type == "text/csv":
        return _extract_csv(path)

    if suffix == ".xlsx" or mime_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet":
        return _extract_xlsx(path)

    if suffix == ".pptx" or mime_type == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
        return _extract_pptx(path)

    if suffix == ".pdf":
        return extract_pdf(path)

    # Unsupported format
    raise ValueError("Unsupported document format")


def extract_pdf(path: str) -> tuple[list[dict], dict, int]:
    with fitz.open(path) as pdf:
        page_count = len(pdf)
        max_pages = get_settings().max_document_pages
        if page_count > max_pages:
            raise ValueError(f"Document exceeds the {max_pages}-page limit")
        metadata = dict(pdf.metadata or {})
        metadata["ocr_available"] = TESSERACT_AVAILABLE
        metadata["pages_without_text"] = []
        pages = []
        for index, page in enumerate(pdf, start=1):
            text = page.get_text("text")
            if text.strip():
                pages.append({"page_number": index, "text": normalize_text(text)})
            else:
                metadata["pages_without_text"].append(index)
                if TESSERACT_AVAILABLE:
                    try:
                        pix = page.get_pixmap(dpi=200)
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        ocr_text = pytesseract.image_to_string(img)
                        pages.append({"page_number": index, "text": normalize_text(ocr_text)})
                    except Exception:
                        logger.exception("OCR failed for PDF page %s", index)
                        pages.append({"page_number": index, "text": ""})
                else:
                    pages.append({"page_number": index, "text": ""})
        return pages, metadata, page_count
    
    return [], {}, 0


def chunk_text(pages: list[dict], chunk_size: int, overlap: int) -> list[dict]:
    if overlap >= chunk_size:
        overlap = max(0, chunk_size - 1)
    chunks: list[dict] = []
    cursor = 0
    
    for page in pages:
        text = page["text"]
        if not text:
            continue
        start = 0
        while start < len(text):
            end = min(start + chunk_size, len(text))
            segment = text[start:end].strip()
            if segment:
                chunks.append({
                    "chunk_index": cursor,
                    "text": segment,
                    "page_numbers": [page["page_number"]],
                })
                cursor += 1
            if end >= len(text):
                break
            start = max(0, end - overlap)
    
    return chunks
