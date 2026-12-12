import hmac

from odoo import http
from odoo.http import request

AI_FIELDS = {'ai_category', 'ai_diagnosis', 'ai_suggested_parts', 'ai_status'}


class RepairApi(http.Controller):

    def _is_authorized(self):
        token = request.env['ir.config_parameter'].sudo().get_param('repair.api_token')
        header = request.httprequest.headers.get('Authorization', '')
        return bool(token) and hmac.compare_digest(header, f'Bearer {token}')

    def _deny(self):
        return request.make_json_response({'error': 'unauthorized'}, status=401)

    def _ticket(self, ticket_id):
        return request.env['repair.ticket'].sudo().browse(ticket_id).exists()

    # Lecture d'un ticket (workflow 1 et 2)
    @http.route('/repair/api/ticket/<int:ticket_id>', type='http', auth='public',
                methods=['GET'], csrf=False)
    def get_ticket(self, ticket_id, **kw):
        if not self._is_authorized():
            return self._deny()
        t = self._ticket(ticket_id)
        if not t:
            return request.make_json_response({'error': 'not found'}, status=404)
        return request.make_json_response({
            'id': t.id, 'name': t.name, 'state': t.state,
            'description': t.description,
            'photo': t.photo.decode() if t.photo else None,  # base64
            'partner': t.partner_id.name,
            'device': t.device_id.name, 'device_type': t.device_id.device_type,
            'ai_category': t.ai_category, 'final_diagnosis': t.final_diagnosis,
            'priority': t.priority,
            'parts_needed': [{'product_id': l.product_id.id, 'name': l.product_id.display_name,
                              'qty': l.quantity} for l in t.part_line_ids],
        })

    # Résultat de l'analyse IA (workflow 1)
    @http.route('/repair/api/ticket/<int:ticket_id>/ai_result', type='http', auth='public',
                methods=['POST'], csrf=False)
    def ai_result(self, ticket_id, **kw):
        if not self._is_authorized():
            return self._deny()
        t = self._ticket(ticket_id)
        if not t:
            return request.make_json_response({'error': 'not found'}, status=404)
        data = request.get_json_data()
        vals = {k: v for k, v in data.items() if k in AI_FIELDS}
        try:
            t.write(vals)
        except (ValueError, TypeError) as exc:
            return request.make_json_response({'error': str(exc)}, status=400)
        return request.make_json_response({'ok': True, 'ticket': t.name})

    # Techniciens avec compétences et charge (workflow 2)
    @http.route('/repair/api/technicians', type='http', auth='public',
                methods=['GET'], csrf=False)
    def technicians(self, **kw):
        if not self._is_authorized():
            return self._deny()
        users = request.env['res.users'].sudo().search([('is_repair_technician', '=', True)])
        return request.make_json_response([{
            'id': u.id, 'name': u.name,
            'skills': u.repair_skill_ids.mapped('name'),
            'open_count': u.repair_open_count,
        } for u in users])

    # Proposition d'affectation (workflow 2)
    @http.route('/repair/api/ticket/<int:ticket_id>/proposal', type='http', auth='public',
                methods=['POST'], csrf=False)
    def proposal(self, ticket_id, **kw):
        if not self._is_authorized():
            return self._deny()
        t = self._ticket(ticket_id)
        if not t:
            return request.make_json_response({'error': 'not found'}, status=404)
        data = request.get_json_data()
        t.write({
            'proposed_technician_id': data.get('technician_id'),
            'proposal_score': data.get('score', 0.0),
        })
        return request.make_json_response({'ok': True})