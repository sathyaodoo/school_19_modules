from datetime import date

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user


class VidyadeepamCase(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.class_7 = cls.env['school.class'].create({'name': 'VD Class 7', 'code': 'VD7'})
        cls.class_9 = cls.env['school.class'].create({'name': 'VD Class 9', 'code': 'VD9'})
        cls.exam = cls.env['vidyadeepam.exam'].create({
            'name': 'Vidyadeepam Test', 'exam_date': date(2027, 1, 10), 'reporting_time': 9.0,
            'class_ids': [(6, 0, cls.class_7.ids)],
            'centre_ids': [(0, 0, {'name': 'Centre A', 'capacity': 2}), (0, 0, {'name': 'Centre B', 'capacity': 5})],
            'category_ids': [(0, 0, {'name': 'Full', 'rank_from': 1, 'rank_to': 1}),
                             (0, 0, {'name': 'Merit', 'rank_from': 2, 'rank_to': 3})],
        })
        cls.staff = new_test_user(cls.env, login='vd_staff', groups='school_vidyadeepam.group_vd_user')
        cls.manager = new_test_user(cls.env, login='vd_manager', groups='school_vidyadeepam.group_vd_manager')

    def _apps(self, count, klass=None):
        return self.env['vidyadeepam.application'].create([{
            'exam_id': self.exam.id, 'applicant_name': 'Cand %s' % i, 'dob': date(2013, 5, 1), 'current_school': 'GHS',
            'applying_class_id': (klass or self.class_7).id, 'guardian_name': 'Parent', 'phone': '98470000%02d' % i,
        } for i in range(count)])

    def test_full_workflow(self):
        self.assertEqual(self._apps(1, self.class_9).eligibility, 'not_eligible')
        apps = self._apps(5)
        self.assertTrue(apps[0].name.startswith('VDA/'))
        apps.with_user(self.staff).action_verify()
        self.exam.with_user(self.staff).action_generate_hall_tickets()
        tickets = apps.hall_ticket_ids
        self.assertEqual(len(tickets), 5)
        self.assertEqual([t.centre_id.name for t in tickets].count('Centre A'), 2)
        self.assertEqual(tickets[0].reporting_time, 9.0)

        tickets[:4].with_user(self.staff).action_present()
        tickets[4].with_user(self.staff).action_absent()
        for app, marks in zip(apps[:4], [90, 80, 80, 30]):
            app.with_user(self.staff).marks = marks
        self.exam.with_user(self.staff).action_compute_ranks()
        self.assertEqual(apps[:4].mapped('rank'), [1, 2, 2, 4])
        self.assertEqual([a.category_id.name for a in apps[:4]], ['Full', 'Merit', 'Merit', False])

        with self.assertRaises(UserError):
            apps[0].with_user(self.staff).action_approve_award()
        apps.with_user(self.manager).action_approve_award()
        self.assertEqual(apps[0].approved_by, self.manager)
        self.assertEqual(apps[3].award_status, 'none')
        apps[0].with_user(self.manager).action_mark_awarded()
        self.assertEqual(apps[0].award_status, 'awarded')

    def test_reports_render(self):
        apps = self._apps(1)
        apps.action_verify()
        self.exam.action_generate_hall_tickets()
        for ref, ids in (('school_vidyadeepam.report_vd_application', apps.ids),
                         ('school_vidyadeepam.report_vd_hall_ticket', apps.hall_ticket_ids.ids),
                         ('school_vidyadeepam.report_vd_attendance', self.exam.ids),
                         ('school_vidyadeepam.report_vd_result', self.exam.ids)):
            self.assertIn(b'VIDYADEEPAM', self.env['ir.actions.report']._render_qweb_html(ref, ids)[0])
