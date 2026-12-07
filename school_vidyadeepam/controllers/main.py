from odoo import http
from odoo.http import request

FIELDS = ['applicant_name', 'dob', 'current_school', 'applying_class_id', 'guardian_name', 'phone']


class VidyadeepamWebsite(http.Controller):

    def _find(self, application_no, dob):
        if not application_no or not dob:
            return request.env['vidyadeepam.application']
        return request.env['vidyadeepam.application'].sudo().search(
            [('name', '=', application_no.strip()), ('dob', '=', dob)], limit=1)

    @http.route('/vidyadeepam', type='http', auth='public', website=True)
    def landing(self, **kw):
        exams = request.env['vidyadeepam.exam'].sudo().search([('state', '=', 'open')])
        return request.render('school_vidyadeepam.vd_landing', {'exams': exams})

    @http.route('/vidyadeepam/<int:exam_id>/apply', type='http', auth='public', website=True, methods=['GET', 'POST'])
    def apply(self, exam_id, **post):
        exam = request.env['vidyadeepam.exam'].sudo().browse(exam_id).exists()
        if not exam or exam.state != 'open':
            return request.redirect('/vidyadeepam')
        if request.httprequest.method == 'POST' and all(post.get(f) for f in FIELDS) \
                and int(post['applying_class_id']) in exam.class_ids.ids:
            app = request.env['vidyadeepam.application'].sudo().create(
                dict({f: post[f] for f in FIELDS}, exam_id=exam.id, applying_class_id=int(post['applying_class_id'])))
            return request.render('school_vidyadeepam.vd_status', {'app': app})
        return request.render('school_vidyadeepam.vd_apply', {'exam': exam})

    @http.route('/vidyadeepam/status', type='http', auth='public', website=True, methods=['POST'])
    def status(self, application_no=None, dob=None, **kw):
        app = self._find(application_no, dob)
        if not app:
            return request.redirect('/vidyadeepam')
        return request.render('school_vidyadeepam.vd_status', {'app': app})

    @http.route('/vidyadeepam/hall-ticket', type='http', auth='public', website=True, methods=['POST'])
    def hall_ticket(self, application_no=None, dob=None, **kw):
        ticket = self._find(application_no, dob).hall_ticket_ids
        if not ticket:
            return request.redirect('/vidyadeepam')
        pdf, _type = request.env['ir.actions.report'].sudo()._render_qweb_pdf(
            'school_vidyadeepam.report_vd_hall_ticket', ticket.ids)
        return request.make_response(pdf, headers=[('Content-Type', 'application/pdf')])
