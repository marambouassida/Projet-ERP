import logging

import requests
from odoo import Command, api, fields, models

_logger = logging.getLogger(__name__)

OPEN_STATES = ['diagnosis', 'waiting_validation', 'repair', 'waiting_parts']


class RepairTicket(models.Model):
    _name = 'repair.ticket'
    _description = 'Ticket de réparation'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'priority desc, id desc'

    name = fields.Char(string='Référence', readonly=True, copy=False, default='Nouveau')
    partner_id = fields.Many2one('res.partner', string='Client', required=True, tracking=True)
    device_id = fields.Many2one(
        'repair.device', string='Appareil', required=True, tracking=True,
        domain="[('partner_id', '=', partner_id)]")
    description = fields.Text(string='Description de la panne', required=True)
    photo = fields.Image(string='Photo de la panne', max_width=1024, max_height=1024)

    state = fields.Selection([
        ('new', 'Nouvelle demande'),
        ('diagnosis', 'En diagnostic'),
        ('waiting_validation', 'En attente de validation'),
        ('repair', 'En réparation'),
        ('waiting_parts', 'En attente de pièces'),
        ('done', 'Terminée'),
        ('delivered', 'Livrée'),
    ], string='Statut', default='new', required=True, tracking=True,
        group_expand='_read_group_state')
    priority = fields.Selection(
        [('0', 'Normale'), ('1', 'Haute'), ('2', 'Urgente')], string='Priorité', default='0')
    deadline_date = fields.Date(string="Date limite d'intervention")
    technician_id = fields.Many2one(
        'res.users', string='Technicien', tracking=True,
        domain="[('is_repair_technician', '=', True)]")

    # --- Remplis par n8n (workflow 1) ---
    ai_status = fields.Selection([
        ('pending', 'En attente'), ('done', 'Analyse terminée'), ('failed', 'Échec'),
    ], string='Statut IA', default='pending', copy=False)
    ai_category = fields.Selection([
        ('screen', 'Écran'), ('battery', 'Batterie'), ('power', 'Alimentation'),
        ('software', 'Logiciel'), ('other', 'Autre'),
    ], string='Catégorie de panne (IA)', copy=False)
    ai_diagnosis = fields.Text(string='Diagnostic préliminaire (IA)', copy=False)
    ai_suggested_parts = fields.Text(string='Pièces suggérées (IA)', copy=False)

    # --- Validation technicien (déclenche le workflow 2) ---
    diagnosis_validated = fields.Boolean(string='Diagnostic validé', copy=False, tracking=True)
    final_diagnosis = fields.Text(string='Diagnostic validé / corrigé')

    # --- Remplis par n8n (workflow 2) ---
    proposed_technician_id = fields.Many2one(
        'res.users', string='Technicien proposé (IA)', copy=False)
    proposal_score = fields.Float(string='Score de la proposition', copy=False)

    # --- Relations ---
    diagnosis_ids = fields.One2many('repair.diagnosis', 'ticket_id', string='Diagnostics')
    part_line_ids = fields.One2many('repair.part.line', 'ticket_id', string='Pièces utilisées')
    warranty_ids = fields.One2many('repair.warranty', 'ticket_id', string='Garanties')

    # --- Devis ---
    labor_hours = fields.Float(string="Heures de main-d'œuvre")
    labor_rate = fields.Float(string='Taux horaire', default=30.0)
    amount_total = fields.Float(string='Total estimé', compute='_compute_amount_total')
    sale_order_id = fields.Many2one('sale.order', string='Devis', copy=False, readonly=True)

    # ------------------------------------------------------------------
    @api.model
    def _read_group_state(self, states, domain):
        return [key for key, _label in self._fields['state'].selection]

    @api.depends('part_line_ids.subtotal', 'labor_hours', 'labor_rate')
    def _compute_amount_total(self):
        for rec in self:
            rec.amount_total = sum(rec.part_line_ids.mapped('subtotal')) \
                + rec.labor_hours * rec.labor_rate

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'Nouveau') == 'Nouveau':
                vals['name'] = self.env['ir.sequence'].next_by_code('repair.ticket') or 'Nouveau'
        records = super().create(vals_list)
        for rec in records:
            rec._notify_n8n('repair.n8n_webhook_new_ticket')
        return records

    # ------------------------------------------------------------------
    def _notify_n8n(self, param_key):
        """Appelle le webhook n8n APRÈS le commit (le ticket existe alors en base)."""
        self.ensure_one()
        url = self.env['ir.config_parameter'].sudo().get_param(param_key)
        if not url:
            return
        payload = {'ticket_id': self.id, 'name': self.name, 'state': self.state}

        def _send():
            try:
                requests.post(url, json=payload, timeout=5)
            except Exception as exc:  # ne jamais bloquer Odoo à cause de n8n
                _logger.warning("Webhook n8n %s en échec : %s", param_key, exc)

        self.env.cr.postcommit.add(_send)

    # ------------------------------------------------------------------
    def action_start_diagnosis(self):
        self.write({'state': 'diagnosis'})

    def action_validate_diagnosis(self):
        for rec in self:
            rec.write({
                'diagnosis_validated': True,
                'final_diagnosis': rec.final_diagnosis or rec.ai_diagnosis,
            })
            rec._notify_n8n('repair.n8n_webhook_diagnosis_validated')

    def action_accept_proposal(self):
        for rec in self.filtered('proposed_technician_id'):
            rec.technician_id = rec.proposed_technician_id

    def action_create_quote(self):
        self.ensure_one()
        labor = self.env.ref('repair_center_management.product_labor')
        lines = [Command.create({
            'product_id': labor.id,
            'name': f"Main-d'œuvre {self.name}",
            'product_uom_qty': self.labor_hours or 1.0,
            'price_unit': self.labor_rate,
        })]
        for line in self.part_line_ids:
            lines.append(Command.create({
                'product_id': line.product_id.id,
                'product_uom_qty': line.quantity,
                'price_unit': line.price_unit,
            }))
        order = self.env['sale.order'].create({
            'partner_id': self.partner_id.id,
            'origin': self.name,
            'order_line': lines,
        })
        self.write({'sale_order_id': order.id, 'state': 'waiting_validation'})
        return {
            'type': 'ir.actions.act_window', 'res_model': 'sale.order',
            'res_id': order.id, 'view_mode': 'form',
        }

    def action_start_repair(self):
        self.write({'state': 'repair'})

    def action_waiting_parts(self):
        self.write({'state': 'waiting_parts'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_deliver(self):
        for rec in self:
            if not rec.warranty_ids:
                self.env['repair.warranty'].create({'ticket_id': rec.id})
        self.write({'state': 'delivered'})