from datetime import date

from odoo import http
from odoo.tests import HttpCase


class VidyadeepamWebsiteCase(HttpCase):

    def test_public_registration_and_status(self):
        klass = self.env['school.class'].create({
            'name': 'VD Web Class',
            'code': 'VDW',
        })
        exam = self.env['vidyadeepam.exam'].create({
            'name': 'Vidyadeepam Web Test',
            'state': 'open',
            'exam_date': date(2027, 1, 10),
            'class_ids': [(6, 0, klass.ids)],
            'centre_ids': [(0, 0, {'name': 'Web Centre'})],
        })
        self.authenticate(None, None)
        res = self.url_open('/vidyadeepam')
        self.assertIn('Vidyadeepam Web Test', res.text)

        token = http.Request.csrf_token(self)
        res = self.url_open('/vidyadeepam/%s/apply' % exam.id, data={
            'csrf_token': token,
            'applicant_name': 'Web Kid',
            'dob': '2013-04-05',
            'current_school': 'GHS',
            'applying_class_id': str(klass.id),
            'guardian_name': 'Parent',
            'phone': '9847011111',
        })
        app = exam.application_ids
        self.assertEqual(len(app), 1)
        self.assertIn(app.name, res.text)

        res = self.url_open('/vidyadeepam/status', data={
            'csrf_token': token,
            'application_no': app.name,
            'dob': '2013-04-05',
        })
        self.assertIn('Web Kid', res.text)

        res = self.url_open('/vidyadeepam/status', data={
            'csrf_token': token,
            'application_no': app.name,
            'dob': '2012-01-01',
        })
        self.assertNotIn('Web Kid', res.text)
