from odoo import fields, models, _
from odoo.exceptions import UserError


class VidyadeepamExam(models.Model):
    _name = 'vidyadeepam.exam'
    _description = 'Vidyadeepam Scholarship Examination'

    name = fields.Char(string='Examination', required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('open', 'Registration Open'),
        ('closed', 'Registration Closed'),
        ('held', 'Exam Held'),
        ('published', 'Results Published'),
    ], string='Status', default='draft', required=True)
    exam_date = fields.Date(string='Exam Date', required=True)
    reporting_time = fields.Float(string='Reporting Time')
    class_ids = fields.Many2many('school.class', string='Eligible Classes', required=True)
    centre_ids = fields.One2many('vidyadeepam.centre', 'exam_id', string='Exam Centres')
    category_ids = fields.One2many('vidyadeepam.category', 'exam_id', string='Scholarship Categories')
    application_ids = fields.One2many('vidyadeepam.application', 'exam_id', string='Applications')

    def action_open_registration(self):
        self.write({'state': 'open'})

    def action_close_registration(self):
        self.write({'state': 'closed'})

    def action_mark_held(self):
        self.write({'state': 'held'})

    def action_generate_hall_tickets(self):
        self.ensure_one()
        apps = self.application_ids.filtered(lambda a: a.verification_status == 'verified' and not a.hall_ticket_ids)
        for app in apps:
            centre = self.centre_ids.filtered(lambda c: c.capacity > len(c.ticket_ids))[:1]
            if not centre:
                raise UserError(_("All exam centres are full."))
            self.env['vidyadeepam.hall.ticket'].create({
                'application_id': app.id,
                'centre_id': centre.id,
                'exam_date': self.exam_date,
                'reporting_time': self.reporting_time,
            })

    def action_compute_ranks(self):
        self.ensure_one()
        present = self.application_ids.filtered(lambda a: a.hall_ticket_ids.attendance == 'present')
        rank, previous = 0, None
        for position, app in enumerate(present.sorted(lambda a: -a.marks), start=1):
            if app.marks != previous:
                rank, previous = position, app.marks
            category = self.category_ids.filtered(lambda c: c.rank_from <= rank <= c.rank_to)[:1]
            app.write({
                'rank': rank,
                'category_id': category.id,
                'award_status': 'pending' if category else 'none',
            })

    def action_publish_results(self):
        self.env['vidyadeepam.application']._check_approver()
        self.write({'state': 'published'})


class VidyadeepamCentre(models.Model):
    _name = 'vidyadeepam.centre'
    _description = 'Vidyadeepam Exam Centre'

    exam_id = fields.Many2one('vidyadeepam.exam', required=True, ondelete='cascade')
    name = fields.Char(string='Exam Centre', required=True)
    capacity = fields.Integer(string='Seats', default=100)
    ticket_ids = fields.One2many('vidyadeepam.hall.ticket', 'centre_id')


class VidyadeepamCategory(models.Model):
    _name = 'vidyadeepam.category'
    _description = 'Vidyadeepam Scholarship Category'
    _order = 'rank_from'

    exam_id = fields.Many2one('vidyadeepam.exam', required=True, ondelete='cascade')
    name = fields.Char(string='Scholarship Category', required=True)
    rank_from = fields.Integer(string='From Rank', required=True)
    rank_to = fields.Integer(string='To Rank', required=True)
