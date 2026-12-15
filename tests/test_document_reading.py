import unittest
from unittest.mock import patch
import pymupdf
from document_reading import read_document,fields_from_text

class DocumentReadingTests(unittest.TestCase):
    def test_pdf_text_preserves_evidence_and_extracts_fields(self):
        pdf=pymupdf.open();page=pdf.new_page();page.insert_text((30,50),'Nombre: Ana Ciudadana Demo\nRUN: DEMO-CU-001\nNacimiento: 01/01/1990')
        result=read_document(pdf.tobytes(),'application/pdf')
        self.assertEqual(result['method'],'Texto PDF');self.assertEqual(result['error'],'')
        fields=fields_from_text(result['text']);self.assertEqual(fields['birth_date'],'1990-01-01');self.assertEqual(fields['name'],'Ana Ciudadana Demo');self.assertEqual(fields['personal_id'],'DEMO-CU-001')

    def test_image_without_ocr_engine_reports_reason(self):
        pdf=pymupdf.open();page=pdf.new_page();page.insert_text((30,50),'Imagen ficticia')
        raw=page.get_pixmap().tobytes('png');read_document.cache_clear()
        with patch('document_reading.shutil.which',return_value=None):
            result=read_document(raw,'image/png')
        self.assertEqual(result['text'],'');self.assertIn('OCR no disponible',result['error'])
        read_document.cache_clear()

    def test_nombres_and_apellidos_labels_do_not_consume_prefix(self):
        fields=fields_from_text('NOMBRES\nANA\nAPELLIDOS\nCIUDADANA DEMO\nFECHA DE NACIMIENTO\n25.10.2003')
        self.assertEqual(fields['name'],'ANA CIUDADANA DEMO');self.assertEqual(fields['birth_date'],'2003-10-25')
