from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

class SchoolGrade(models.Model):
    _name = 'school.grade'
    _description = 'Grading System'
    _order = 'grade_point desc'
    _rec_name = 'grade'

    grade = fields.Char(string='Grade', required=True)
    min_mark = fields.Float(string='Min Percentage', required=True)
    max_mark = fields.Float(string='Max Percentage', required=True)
    grade_point = fields.Float(string='Grade Point (GPA)', required=True)

    _grade_uniq = models.Constraint(
        'unique(grade)', 'Grade name must be unique!'
    )

    @api.constrains('min_mark', 'max_mark', 'grade_point')
    def _check_marks(self):
        for record in self:
            if record.min_mark >= record.max_mark:
                raise ValidationError(_("Percentage range already exists. Please enter a different range."))
            if record.min_mark < 0 or record.max_mark > 100:
                raise ValidationError(_("Percentage range already exists. Please enter a different range."))
            if record.grade_point < 0:
                raise ValidationError(_("Percentage range already exists. Please enter a different range."))

    @api.constrains('min_mark', 'max_mark')
    def _check_overlapping_ranges(self):
        for record in self:
            overlapping = self.search([
                ('id', '!=', record.id),
                ('min_mark', '<=', record.max_mark),
                ('max_mark', '>=', record.min_mark),
            ], limit=1)
            if overlapping:
                raise ValidationError(_("Percentage range already exists. Please enter a different range."))
