from odoo import api, fields, models


class VidyadeepamHallTicket(models.Model):
    _name = 'vidyadeepam.hall.ticket'
    _description = 'Vidyadeepam Hall Ticket'
    _order = 'name'

    name = fields.Char(string='Hall Ticket No', readonly=True, copy=False)
    application_id = fields.Many2one('vidyadeepam.application', string='Application No', required=True,
                                     ondelete='cascade')
    centre_id = fields.Many2one('vidyadeepam.centre', string='Exam Centre', required=True)
    exam_date = fields.Date(string='Exam Date', required=True)
    reporting_time = fields.Float(string='Reporting Time')
    attendance = fields.Selection([('not_marked', 'Not Marked'), ('present', 'Present'), ('absent', 'Absent')],
                                  string='Attendance', default='not_marked', required=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            vals['name'] = self.env['ir.sequence'].next_by_code('vidyadeepam.hall.ticket')
        return super().create(vals_list)

    def action_present(self):
        self.write({'attendance': 'present'})

    def action_absent(self):
        self.write({'attendance': 'absent'})
