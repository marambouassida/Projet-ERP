from odoo import api, fields, models


class RepairPartLine(models.Model):
    _name = 'repair.part.line'
    _description = 'Pièce utilisée dans une réparation'

    ticket_id = fields.Many2one('repair.ticket', required=True, ondelete='cascade')
    product_id = fields.Many2one(
        'product.product', string='Pièce', required=True,
        domain=[('type', '=', 'consu')])
    quantity = fields.Float(string='Quantité', default=1.0)
    price_unit = fields.Float(
        string='Prix unitaire', compute='_compute_price_unit', store=True, readonly=False)
    subtotal = fields.Float(string='Sous-total', compute='_compute_subtotal', store=True)

    @api.depends('product_id')
    def _compute_price_unit(self):
        for line in self:
            line.price_unit = line.product_id.lst_price

    @api.depends('quantity', 'price_unit')
    def _compute_subtotal(self):
        for line in self:
            line.subtotal = line.quantity * line.price_unit