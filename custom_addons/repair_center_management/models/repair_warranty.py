from dateutil.relativedelta import relativedelta
from odoo import api, fields, models


class RepairWarranty(models.Model):
    _name = 'repair.warranty'
    _description = 'Garantie de réparation'

    ticket_id = fields.Many2one('repair.ticket', required=True, ondelete='cascade')
    device_id = fields.Many2one(related='ticket_id.device_id', store=True)
    start_date = fields.Date(default=fields.Date.context_today, required=True)
    duration_months = fields.Integer(string='Durée (mois)', default=3)
    end_date = fields.Date(compute='_compute_end_date', store=True)
    is_active = fields.Boolean(string='Garantie active', compute='_compute_is_active')

    @api.depends('start_date', 'duration_months')
    def _compute_end_date(self):
        for rec in self:
            rec.end_date = rec.start_date + relativedelta(months=rec.duration_months) \
                if rec.start_date else False

    @api.depends('end_date')
    def _compute_is_active(self):
        today = fields.Date.context_today(self)
        for rec in self:
            rec.is_active = bool(rec.end_date and rec.end_date >= today)