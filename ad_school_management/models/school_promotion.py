import re

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError, UserError


def _section_key(name):
    """'Sec - A', 'sec A', 'SEC-A' -> 'seca' (so sections match across classes)."""
    return re.sub(r'[^a-z0-9]', '', (name or '').lower())


def _class_number(cls):
    """'Class 9' / 'class 10' -> 9 / 10 (None when the name has no number)."""
    m = re.search(r'\d+', cls.name or '')
    return int(m.group()) if m else None


class SchoolPromotion(models.Model):
    _name = 'school.promotion'
    _description = 'Student Promotion'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char(string='Description', compute='_compute_name', store=True)
    academic_year_from_id = fields.Many2one('school.academic.year', string='From Academic Year', required=True, tracking=True)
    academic_year_to_id = fields.Many2one('school.academic.year', string='To Academic Year', required=True, tracking=True)
    class_from_id = fields.Many2one('school.class', string='From Class', required=True, tracking=True)
    class_to_id = fields.Many2one('school.class', string='To Class', required=True, tracking=True)

    student_ids = fields.Many2many('school.student', 'school_promotion_student_rel', 'promotion_id', 'student_id',
                                   string='Students to Promote')
    student_count = fields.Integer(string='Students', compute='_compute_student_count')
    ignore_unpaid_fees = fields.Boolean(
        string='Ignore Unpaid Fees', default=False, tracking=True,
        help="Allow promoting students who have unpaid or uninvoiced fees for the current academic year.")
    state = fields.Selection([
        ('draft', 'Draft'),
        ('done', 'Done')
    ], string='Status', default='draft', required=True, tracking=True)

    # ------------------------------------------------------------------
    # Computes / constraints
    # ------------------------------------------------------------------
    @api.depends('class_from_id', 'class_to_id', 'academic_year_from_id', 'academic_year_to_id')
    def _compute_name(self):
        for rec in self:
            if rec.class_from_id and rec.class_to_id:
                rec.name = f"Promote: {rec.class_from_id.name} -> {rec.class_to_id.name}"
            else:
                rec.name = "New Promotion"

    @api.depends('student_ids')
    def _compute_student_count(self):
        for rec in self:
            rec.student_count = len(rec.student_ids)

    @api.constrains('academic_year_from_id', 'academic_year_to_id', 'class_from_id', 'class_to_id')
    def _check_promotion_rules(self):
        for rec in self:
            if rec.academic_year_from_id == rec.academic_year_to_id:
                raise ValidationError(_("From and To Academic Years must be different!"))
            if rec.academic_year_to_id.date_start <= rec.academic_year_from_id.date_start:
                raise ValidationError(_(
                    "To Academic Year (%(to)s) must come after From Academic Year (%(frm)s).",
                    to=rec.academic_year_to_id.name, frm=rec.academic_year_from_id.name))
            if rec.class_from_id == rec.class_to_id:
                raise ValidationError(_("From and To Classes must be different!"))
            frm_no = _class_number(rec.class_from_id)
            to_no = _class_number(rec.class_to_id)
            if frm_no is not None and to_no is not None:
                # e.g. "Class 9" -> "class 10": only the next number is allowed
                if to_no != frm_no + 1:
                    raise ValidationError(_(
                        "Students of %(frm)s can only be promoted to the next class.",
                        frm=rec.class_from_id.name))
                continue
            # Classes without a number in the name (LKG, UKG...): use Sequence
            classes = self.env['school.class'].search([], order='sequence, id')
            if rec.class_from_id in classes:
                idx = classes.ids.index(rec.class_from_id.id)
                if idx + 1 >= len(classes) or rec.class_to_id != classes[idx + 1]:
                    raise ValidationError(_(
                        "Students of %(frm)s can only be promoted to the next class.",
                        frm=rec.class_from_id.name))

    # ------------------------------------------------------------------
    # Automatic student fetch (no manual step)
    # ------------------------------------------------------------------
    def _get_students_to_promote(self):
        """All current students of the From Class in the From Academic Year
        (alumni and inactive students are left out)."""
        self.ensure_one()
        if not (self.class_from_id and self.academic_year_from_id):
            return self.env['school.student']
        return self.env['school.student'].search([
            ('class_id', '=', self.class_from_id.id),
            ('academic_year_id', '=', self.academic_year_from_id.id),
            ('student_status', 'not in', ('alumni', 'inactive')),
        ], order='section_id, roll_number, name')

    def _fill_students(self):
        """Put every student of the From Class / Year on the draft promotions."""
        for rec in self.filtered(lambda r: r.state == 'draft'):
            rec.student_ids = [fields.Command.set(rec._get_students_to_promote().ids)]

    @api.onchange('class_from_id', 'academic_year_from_id')
    def _onchange_load_students(self):
        """On screen: choosing the From Class / From Academic Year fills the list at once."""
        if self.state == 'draft':
            self.student_ids = [fields.Command.set(self._get_students_to_promote().ids)]

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Saved without a student list (import, code, quick create): fetch them.
        records.filtered(lambda r: not r.student_ids)._fill_students()
        return records

    def write(self, vals):
        res = super().write(vals)
        # From Class / Year changed without a new list: fetch again.
        if ({'class_from_id', 'academic_year_from_id'} & set(vals)) and 'student_ids' not in vals:
            self._fill_students()
        return res

    @api.model
    def _fill_empty_draft_promotions(self):
        """Run on module upgrade: draft promotions saved with no students get them."""
        self.search([('state', '=', 'draft'), ('student_ids', '=', False)])._fill_students()

    # ------------------------------------------------------------------
    # Execute
    # ------------------------------------------------------------------
    def _target_section_map(self):
        """Sections of the To Class, keyed by normalised name."""
        self.ensure_one()
        sections = self.env['school.section'].search([('class_id', '=', self.class_to_id.id)])
        return {_section_key(s.name): s for s in sections}

    def action_promote(self):
        Fee = self.env['school.student.fee']
        for rec in self:
            if rec.state != 'draft':
                raise UserError(_("This promotion has already been executed."))

            # 1. Make sure the students are there (fetched automatically)
            if not rec.student_ids:
                rec._fill_students()
            if not rec.student_ids:
                raise ValidationError(_("No students found in %(cls)s for %(year)s.",
                                        cls=rec.class_from_id.name, year=rec.academic_year_from_id.name))

            # 2. Students who moved class since the list was made are dropped
            moved = rec.student_ids.filtered(
                lambda s: s.class_id != rec.class_from_id or s.academic_year_id != rec.academic_year_from_id)
            if moved:
                rec.student_ids = [fields.Command.unlink(s.id) for s in moved]
                rec.message_post(body=_("Not promoted (no longer in %(cls)s %(year)s): %(names)s",
                                        cls=rec.class_from_id.name, year=rec.academic_year_from_id.name,
                                        names=', '.join(moved.mapped('name'))))
            if not rec.student_ids:
                raise ValidationError(_("No students left to promote in %(cls)s for %(year)s.",
                                        cls=rec.class_from_id.name, year=rec.academic_year_from_id.name))

            # 3. Unpaid fees (one message listing everyone)
            if not rec.ignore_unpaid_fees:
                unpaid = Fee.search([
                    ('student_id', 'in', rec.student_ids.ids),
                    ('academic_year_id', '=', rec.academic_year_from_id.id),
                    ('state', 'in', ('draft', 'invoiced')),
                ])
                if unpaid:
                    names = ', '.join(sorted(set(unpaid.mapped('student_id.name'))))
                    raise ValidationError(_(
                        "These students have unpaid or pending fees for %(year)s: %(names)s. "
                        "Clear their balance, remove them from the list, or tick 'Ignore Unpaid Fees'.",
                        year=rec.academic_year_from_id.name, names=names))

            # 4. The To Class must have the same sections (Sec - A -> Sec - A ...)
            section_map = rec._target_section_map()
            missing = sorted({s.section_id.name for s in rec.student_ids
                              if s.section_id and _section_key(s.section_id.name) not in section_map})
            if missing:
                raise ValidationError(_(
                    "%(cls)s has no section matching: %(sections)s. "
                    "Create these sections in %(cls)s first (Academics > Sections).",
                    cls=rec.class_to_id.name, sections=', '.join(missing)))

            # 5. Promote
            for student in rec.student_ids:
                old_class = student.class_id.name
                old_section = student.section_id.name
                old_year = student.academic_year_id.name
                vals = {
                    'class_id': rec.class_to_id.id,
                    'academic_year_id': rec.academic_year_to_id.id,
                    'student_status': 'promoted',
                    'roll_number': False,
                }
                new_section = section_map.get(_section_key(student.section_id.name))
                if new_section:
                    vals['section_id'] = new_section.id
                student.write(vals)
                student.message_post(body=_(
                    "Promoted from %(old_class)s %(old_section)s (%(old_year)s) to %(new_class)s %(new_section)s "
                    "(%(new_year)s) via promotion plan %(plan)s.",
                    old_class=old_class, old_section=old_section or '', old_year=old_year,
                    new_class=rec.class_to_id.name, new_section=student.section_id.name or '',
                    new_year=rec.academic_year_to_id.name, plan=rec.name))

            rec.write({'state': 'done'})
            rec.message_post(body=_("%(count)s student(s) promoted from %(from)s to %(to)s.",
                                    count=len(rec.student_ids),
                                    **{'from': rec.class_from_id.name, 'to': rec.class_to_id.name}))
        return True
