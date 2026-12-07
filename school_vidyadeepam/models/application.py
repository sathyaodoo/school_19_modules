from odoo import api, fields, models, _
from odoo.exceptions import UserError


class VidyadeepamApplication(models.Model):
    _name = 'vidyadeepam.application'
    _description = 'Vidyadeepam Scholarship Application'
    _order = 'id desc'

    name = fields.Char(string='Application No', readonly=True, copy=False)
    exam_id = fields.Many2one('vidyadeepam.exam', string='Examination', required=True)
    applicant_name = fields.Char(string='Applicant Name', required=True)
    dob = fields.Date(string='DOB', required=True)
    current_school = fields.Char(string='Current School', required=True)
    applying_class_id = fields.Many2one('school.class', string='Applying Class', required=True)
    guardian_name = fields.Char(string='Guardian', required=True)
    phone = fields.Char(string='Phone', required=True)
    application_date = fields.Date(string='Application Date', default=fields.Date.context_today, readonly=True)
    eligibility = fields.Selection([('eligible', 'Eligible'), ('not_eligible', 'Not Eligible')],
                                   string='Eligibility', compute='_compute_eligibility', store=True)
    verification_status = fields.Selection([('pending', 'Pending'), ('verified', 'Verified'), ('rejected', 'Rejected')],
                                           string='Verification Status', default='pending', required=True)
    hall_ticket_ids = fields.One2many('vidyadeepam.hall.ticket', 'application_id', string='Hall Ticket')

    marks = fields.Float(string='Marks')
    rank = fields.Integer(string='Rank', readonly=True)
    category_id = fields.Many2one('vidyadeepam.category', string='Scholarship Category', readonly=True)
    approved_by = fields.Many2one('res.users', string='Approved By', readonly=True)
    award_status = fields.Selection([('none', 'No Scholarship'), ('pending', 'Pending'),
                                     ('approved', 'Approved'), ('awarded', 'Awarded')],
                                    string='Award Status', default='none', readonly=True)

    @api.depends('exam_id.class_ids', 'applying_class_id')
    def _compute_eligibility(self):
        for app in self:
            app.eligibility = 'eligible' if app.applying_class_id in app.exam_id.class_ids else 'not_eligible'

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['name'] = self.env['ir.sequence'].next_by_code('vidyadeepam.application')
        return super().create(vals_list)

    def action_verify(self):
        if any(app.eligibility != 'eligible' for app in self):
            raise UserError(_("Only eligible applications can be verified."))
        self.write({'verification_status': 'verified'})

    def action_reject(self):
        self.write({'verification_status': 'rejected'})

    def _check_approver(self):
        if not self.env.user.has_group('school_vidyadeepam.group_vd_manager'):
            raise UserError(_("Only the Vidyadeepam Manager can do this."))

    def action_approve_award(self):
        self._check_approver()
        self.filtered(lambda a: a.award_status == 'pending').write(
            {'award_status': 'approved', 'approved_by': self.env.uid})

    def action_mark_awarded(self):
        self._check_approver()
        self.filtered(lambda a: a.award_status == 'approved').write({'award_status': 'awarded'})
