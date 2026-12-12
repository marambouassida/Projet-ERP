from odoo import api, fields, models


class RepairDevice(models.Model):
    _name = 'repair.device'
    _description = 'Appareil client'
    _inherit = ['mail.thread']

    name = fields.Char(string='Appareil', compute='_compute_name', store=True)
    partner_id = fields.Many2one('res.partner', string='Client', required=True, tracking=True)
    device_type = fields.Selection([
        ('laptop', 'Ordinateur portable'), ('desktop', 'Ordinateur fixe'),
        ('phone', 'Smartphone'), ('tablet', 'Tablette'),
        ('console', 'Console'), ('other', 'Autre'),
    ], string='Type', required=True, default='laptop')
    brand = fields.Char(string='Marque', required=True)
    model = fields.Char(string='Modèle')
    serial_number = fields.Char(string='Numéro de série')
    ticket_ids = fields.One2many('repair.ticket', 'device_id', string='Réparations')
    ticket_count = fields.Integer(compute='_compute_ticket_count')

    _serial_unique = models.Constraint(
        'unique(serial_number)', 'Ce numéro de série existe déjà.')

    @api.depends('brand', 'model', 'serial_number')
    def _compute_name(self):
        for rec in self:
            label = ' '.join(p for p in (rec.brand, rec.model) if p) or 'Nouvel appareil'
            rec.name = f"{label} ({rec.serial_number})" if rec.serial_number else label

    @api.depends('ticket_ids')
    def _compute_ticket_count(self):
        for rec in self:
            rec.ticket_count = len(rec.ticket_ids)