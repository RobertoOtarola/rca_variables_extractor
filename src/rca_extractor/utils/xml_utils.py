"""
xml_utils.py — Utilidades para extraer texto limpio desde documentos XML del SEIA (ICE/RCA).

Los archivos XML descargados desde el SEIA suelen contener un elemento `<Documento>`
con HTML escapado (o XHTML embebido), además de bloques de firma digital XMLDSig
(`<Signature>`, `<KeyInfo>`, `<Signers>`) que no aportan contenido ambiental.
"""

from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

log = logging.getLogger("rca_extractor")


class _TableAwareHTMLTextExtractor(HTMLParser):
    """Convierte HTML a texto plano preservando estructura de párrafos y tablas."""

    _BLOCK_TAGS = frozenset({"p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "br", "hr"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._skip_depth = 0
        self._in_row = False
        self._cell_idx = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in ("script", "style"):
            self._skip_depth += 1
        elif t == "tr":
            self._parts.append("\n")
            self._in_row = True
            self._cell_idx = 0
        elif t in ("td", "th") and self._in_row:
            if self._cell_idx > 0:
                self._parts.append(" | ")
            self._cell_idx += 1
        elif t in self._BLOCK_TAGS:
            self._parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in ("script", "style") and self._skip_depth > 0:
            self._skip_depth -= 1
        elif t == "tr":
            self._in_row = False
            self._cell_idx = 0
            self._parts.append("\n")
        elif t in ("p", "div", "h1", "h2", "h3", "h4", "h5", "h6", "li", "table"):
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if self._skip_depth == 0 and data:
            self._parts.append(data)

    def get_text(self) -> str:
        raw = "".join(self._parts)
        raw = raw.replace("\xa0", " ")
        raw = re.sub(r"[ \t]+", " ", raw)
        raw = re.sub(r" *\n *", "\n", raw)
        raw = re.sub(r"\n{3,}", "\n\n", raw)
        return raw.strip()


def _html_to_clean_text(raw_html: str) -> str:
    """Convierte un fragmento HTML (o texto plano) a texto limpio."""
    parser = _TableAwareHTMLTextExtractor()
    parser.feed(raw_html)
    parser.close()
    return parser.get_text()


def _find_element_by_local_name(root: ET.Element, local_name: str) -> ET.Element | None:
    for elem in root.iter():
        if elem.tag.split("}")[-1] == local_name:
            return elem
    return None


def _extract_raw_from_tree(root: ET.Element) -> str:
    """Extrae el contenido de `<Documento>` (o fallback al contenido del documento sin firmas)."""
    doc_elem = _find_element_by_local_name(root, "Documento")
    if doc_elem is None:
        doc_elem = _find_element_by_local_name(root, "Content")

    if doc_elem is not None:
        if len(doc_elem) > 0:
            return ET.tostring(doc_elem, encoding="unicode", method="html")
        return "".join(doc_elem.itertext())

    # Fallback genérico: omitir bloques de firma XMLDSig si existen
    ignored = {"Signature", "Signers", "Issuer", "KeyInfo", "SignedInfo", "SignatureValue"}
    chunks = [
        "".join(child.itertext())
        for child in root
        if child.tag.split("}")[-1] not in ignored
    ]
    return "\n".join(c for c in chunks if c.strip())


def extract_text_from_xml(xml_path: Path | str) -> str:
    """
    Extrae texto limpio y legible desde un archivo XML del SEIA.

    Soporta XMLs en ISO-8859-1 o UTF-8 con HTML escapado o XHTML embebido
    dentro de `<Documento>`, preservando filas de tablas con separador ` | `.
    """
    path = Path(xml_path)
    try:
        tree = ET.parse(str(path))
        raw_html = _extract_raw_from_tree(tree.getroot())
    except ET.ParseError as exc:
        log.warning("XML malformado en %s (%s). Usando extracción tolerante.", path.name, exc)
        raw_bytes = path.read_bytes()
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            decoded = raw_bytes.decode("latin-1", errors="replace")
        match = re.search(
            r"<(?:\w+:)?Documento\b[^>]*>(.*?)</(?:\w+:)?Documento>",
            decoded,
            re.DOTALL | re.IGNORECASE,
        )
        raw_html = match.group(1) if match else decoded

    clean_text = _html_to_clean_text(raw_html)
    log.debug("Texto extraído de %s: %d caracteres", path.name, len(clean_text))
    return clean_text
