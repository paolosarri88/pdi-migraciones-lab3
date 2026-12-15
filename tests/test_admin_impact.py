import unittest
import test_portal as base


class AdminImpactTests(unittest.TestCase):
    login = base.PortalTests.login

    def test_admin_sees_aggregate_impact_and_staff_does_not(self):
        admin, _ = self.login('admin@demo.pdi.cl', 'Admin2026!')
        data = admin.get('/api/admin/impact?from=2026-01-01&to=2026-12-31').json
        for key in ('issued', 'median_minutes', 'verified_with_migraciones', 'automatic_checks', 'emails_sent', 'reference'):
            self.assertIn(key, data)
        self.assertIn('no es una medición', data['reference']['source'])
        self.assertEqual(admin.get('/api/admin/impact?from=2026-12-31&to=2026-01-01').status_code, 400)
        staff, _ = self.login('funcionario@demo.pdi.cl', 'Funcionario2026!')
        self.assertEqual(staff.get('/api/admin/impact').status_code, 403)


if __name__ == '__main__':
    unittest.main()
