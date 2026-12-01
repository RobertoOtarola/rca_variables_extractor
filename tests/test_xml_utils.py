"""
test_xml_utils.py — Tests unitarios para utils/xml_utils.py.
"""

from rca_extractor.utils.xml_utils import extract_text_from_xml


class TestExtractTextFromXml:
    def test_seia_escaped_html_and_table_and_ignores_signature(self, tmp_path):
        xml_content = """<?xml version="1.0" encoding="ISO-8859-1"?>
<Document xmlns="http://www.e-seia.cl/seia/" Type="DIA">
  <Signers><Signer><PI Type="Rut">12345678-9</PI></Signer></Signers>
  <Content>
    <Documento ID="dia" tipo="xml">&lt;h2&gt;Parque Fotovoltaico Sol&lt;/h2&gt;
    &lt;p&gt;Regi&amp;oacute;n de Atacama&lt;/p&gt;
    &lt;table&gt;&lt;tr&gt;&lt;th&gt;Variable&lt;/th&gt;&lt;th&gt;Valor&lt;/th&gt;&lt;/tr&gt;
    &lt;tr&gt;&lt;td&gt;Potencia&lt;/td&gt;&lt;td&gt;9.9 MW&lt;/td&gt;&lt;/tr&gt;&lt;/table&gt;
    </Documento>
  </Content>
  <Signature><KeyInfo>BASE64_FIRMA_NO_INCLUIR</KeyInfo></Signature>
</Document>"""
        xml_file = tmp_path / "sample.xml"
        xml_file.write_bytes(xml_content.encode("iso-8859-1"))

        text = extract_text_from_xml(xml_file)
        assert "Parque Fotovoltaico Sol" in text
        assert "Región de Atacama" in text
        assert "Variable | Valor" in text
        assert "Potencia | 9.9 MW" in text
        assert "BASE64_FIRMA_NO_INCLUIR" not in text

    def test_xhtml_nested_elements_in_documento(self, tmp_path):
        xml_content = """<?xml version="1.0" encoding="UTF-8"?>
<Document>
  <Content>
    <Documento>
      <p>Central Eólica Sur</p>
      <p>Potencia: 50 MW</p>
    </Documento>
  </Content>
</Document>"""
        xml_file = tmp_path / "nested.xml"
        xml_file.write_text(xml_content, encoding="utf-8")

        text = extract_text_from_xml(xml_file)
        assert "Central Eólica Sur" in text
        assert "Potencia: 50 MW" in text

    def test_malformed_xml_fallback(self, tmp_path):
        raw = "<Document><Content><Documento><p>Proyecto & Solar</p></Documento></Content>"
        xml_file = tmp_path / "broken.xml"
        xml_file.write_text(raw, encoding="utf-8")

        text = extract_text_from_xml(xml_file)
        assert "Proyecto & Solar" in text
