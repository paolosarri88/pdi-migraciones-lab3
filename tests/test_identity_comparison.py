import unittest
from identity_comparison import compare_sources

class SourceComparisonTests(unittest.TestCase):
    def sources(self):
        return {'demo_run':'12345678-5'}, {'Nombres':'Ana','Apellidos':'Ciudadana Demo','Fecha de nacimiento':'1990-01-01'},[
            {'expected':'identity-front','matches':True,'fields':{'name':'ANA CIUDADANA DEMO','personal_id':'12.345.678-5','birth_date':'1990-01-01'}},
            {'expected':'identity-back','matches':True,'fields':{'visa':'PERMANENCIA DEFINITIVA'},'mrz_holder':'Ana Ciudadana Demo'},
            {'expected':'residence','matches':True,'fields':{'name':'Ana Ciudadana Demo','personal_id':'12345678-5','permit':'Residencia definitiva'}}]

    def test_case_accents_spaces_and_run_format_are_equivalent(self):
        owner,form,docs=self.sources();form['Nombres']='Ána';docs[0]['fields']['name']=' ANA   CIUDADANA DEMO '
        checks=compare_sources(owner,form,docs)
        self.assertTrue(checks);self.assertTrue(all(c['ok'] for c in checks))
        self.assertTrue(any(c['field']=='permit' and c['ok'] for c in checks))

    def test_no_registry_is_needed_to_detect_different_run_and_name(self):
        owner,form,docs=self.sources();docs[0]['fields']['name']='Otra Persona';docs[0]['fields']['personal_id']='87654321-K'
        failed=[c for c in compare_sources(owner,form,docs) if not c['ok']]
        self.assertTrue(any(c['sources']==['account','front'] and c['field']=='personal_id' for c in failed))
        self.assertTrue(any(c['sources']==['form','front'] and c['field']=='name' for c in failed))
        self.assertTrue(any(set(c['sources'])=={'front','residence'} for c in failed))

    def test_temporary_and_definitive_are_different(self):
        owner,form,docs=self.sources();docs[1]['fields']['visa']='Residencia temporal'
        self.assertTrue(any(c['field']=='permit' and not c['ok'] for c in compare_sources(owner,form,docs)))

    def test_missing_or_rejected_values_are_not_invented(self):
        owner,form,docs=self.sources();docs[0]['rejected']=True
        self.assertFalse(any('front' in c['sources'] for c in compare_sources(owner,form,docs)))
