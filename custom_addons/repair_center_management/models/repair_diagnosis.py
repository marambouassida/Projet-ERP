from odoo import fields, models


class RepairDiagnosis(models.Model):
    _name = 'repair.diagnosis'
    _description = 'Diagnostic technique'
    _order = 'date desc'

    ticket_id = fields.Many2one('repair.ticket', required=True, ondelete='cascade')
    technician_id = fields.Many2one('res.users', string='Technicien',
                                    default=lambda self: self.env.user)
    date = fields.Datetime(default=fields.Datetime.now)
    findings = fields.Text(string='Constats', required=True)
    solution = fields.Text(string='Solution proposée')
    estimated_hours = fields.Float(string='Durée estimée (h)')