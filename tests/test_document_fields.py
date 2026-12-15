import unittest
from document_fields import inspect_fields,standard_date

FRONT='''CEDULA DE IDENTIDAD
Republica de Chile
Servicio de Registro Civil e Identificacion
Extranjero
Nombres: Ana
Apellidos: Ciudadana Demo
RUN: DEMO-CU-001
Nacionalidad: VEN
Sexo: F
Fecha de nacimiento: 01 ENE 1990
Numero de documento: DEMO-123
Fecha de emision: 01 ENE 2025
Fecha de vencimiento: 31 DIC 2030
Firma del titular'''
BACK='''Visa: Permanencia Definitiva
Profesion: No informada
I<CHLDEMO123456789<<<<<<<<<<<<<
9001010F3012310VEN<<<<<<<<<<<0
DEMO<<ANA<CIUDADANA<<<<<<<<<<<<'''

class DocumentFieldTests(unittest.TestCase):
    def test_front_only_does_not_pass_as_complete_identity(self):
        r=inspect_fields(FRONT,'identity','2026-12-14')
        self.assertTrue(r['matches']);self.assertTrue(r['front']);self.assertFalse(r['back']);self.assertEqual(r['status'],'Faltan datos')
        self.assertEqual(r['fields']['birth_date'],'1990-01-01');self.assertTrue(any('Reverso' in x for x in r['missing']))

    def test_identity_cannot_supply_resolution_fields(self):
        r=inspect_fields(FRONT+'\n'+BACK,'residence','2026-12-14')
        self.assertFalse(r['matches']);self.assertEqual(r['fields'],{});self.assertEqual(r['reference'],'');self.assertEqual(r['status'],'Documento no corresponde')

    def test_complete_identity_and_expiration(self):
        r=inspect_fields(FRONT+'\n'+BACK,'identity','2026-12-14')
        self.assertTrue(r['back']);self.assertEqual(r['status'],'Completo',r['missing']);self.assertEqual(len(r['fields']['mrz']),3)
        expired=inspect_fields(FRONT.replace('31 DIC 2030','14 DIC 2026')+'\n'+BACK,'identity','2026-12-14')
        self.assertIn('Cédula vencida: 2026-12-14',expired['missing'])

    def test_resolution_extracts_only_relevant_grant_fields(self):
        text='''Servicio Nacional de Migraciones
Folio: 999001
RESOLUCIÓN EXENTA
N°999002
OTORGA RESIDENCIA DEFINITIVA EN EL PAÍS.
Santiago, 31-05-2022
Don(a): Ana Ciudadana Demo
RUN:12345678-5 ID:999003
Fecha de Emisión: 31-05-2022 22:31:02'''
        r=inspect_fields(text,'residence','2026-12-14');f=r['fields']
        self.assertTrue(r['matches']);self.assertEqual(r['status'],'Completo',r)
        self.assertEqual(f['resolution_number'],'999002');self.assertEqual(f['folio'],'999001');self.assertEqual(f['name'],'Ana Ciudadana Demo');self.assertEqual(f['granted_on'],'2022-05-31');self.assertNotIn('birth_date',f)

    def test_dates_are_validated_not_just_reformatted(self):
        self.assertEqual(standard_date('25 OCT 2003'),'2003-10-25');self.assertEqual(standard_date('31 FEB 2026'),'')

class ReverseDocumentTests(unittest.TestCase):
    def test_reverse_without_identity_header_extracts_visa_profession_and_mrz(self):
        text='Visa: PERMANANCIA DEFINITIVA\nProfesión: No informada\nIECHL1234567890S15<<<<<<<<<<<<\n9001011M3012315VEN11111111<1<8\nDEMO<PERSONA<<PRUEBA<<<<<<<<<<<'
        text=text.replace('PERMANANCIA','PERMANENCIA')
        result=inspect_fields(text,'identity-back','2026-12-14')
        self.assertTrue(result['matches']);self.assertTrue(result['back']);self.assertEqual(result['missing'],[])
        self.assertEqual(result['fields']['visa'],'PERMANENCIA DEFINITIVA')
        self.assertEqual(result['fields']['profession'],'No informada');self.assertEqual(len(result['fields']['mrz']),3)
        self.assertEqual(result['fields']['birth_date'],'')


class MultilineNameTests(unittest.TestCase):
    def test_two_surname_lines_are_joined_without_next_field(self):
        text=FRONT.replace('Nombres: Ana\nApellidos: Ciudadana Demo','APELLIDOS\nCIUDADANA\nDEMO\nNOMBRES\nANA')
        result=inspect_fields(text,'identity-front','2026-12-14')
        self.assertEqual(result['fields']['surnames'],'CIUDADANA DEMO')
        self.assertEqual(result['fields']['names'],'ANA')
        self.assertEqual(result['fields']['name'],'ANA CIUDADANA DEMO')
        self.assertEqual(result['missing'],[])

    def test_compound_names_and_surnames_keep_all_lines(self):
        text=FRONT.replace('Nombres: Ana\nApellidos: Ciudadana Demo','APELLIDOS\nDE LA TORRE\nPRUEBA\nNOMBRES\nANA\nMARIA')
        fields=inspect_fields(text,'identity-front','2026-12-14')['fields']
        self.assertEqual(fields['names'],'ANA MARIA')
        self.assertEqual(fields['surnames'],'DE LA TORRE PRUEBA')
        self.assertEqual(fields['nationality'],'VEN')

    def test_empty_name_does_not_consume_other_fields(self):
        text=FRONT.replace('Nombres: Ana\nApellidos: Ciudadana Demo','APELLIDOS\nNOMBRES\nANA')
        fields=inspect_fields(text,'identity-front','2026-12-14')['fields']
        self.assertEqual(fields['surnames'],'')
        self.assertEqual(fields['names'],'ANA')
        self.assertIn('Apellidos',inspect_fields(text,'identity-front','2026-12-14')['missing'])
