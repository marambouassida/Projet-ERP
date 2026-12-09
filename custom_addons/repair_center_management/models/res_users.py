from odoo import fields, models

OPEN_STATES = ['diagnosis', 'waiting_validation', 'repair', 'waiting_parts']


class ResUsers(models.Model):
    _inherit = 'res.users'

    is_repair_technician = fields.Boolean(string='Technicien de réparation')
    repair_skill_ids = fields.Many2many('repair.skill', string='Compétences')
    repair_open_count = fields.Integer(
        string='Interventions en cours', compute='_compute_repair_open_count')

    def _compute_repair_open_count(self):
        data = self.env['repair.ticket']._read_group(
            [('technician_id', 'in', self.ids), ('state', 'in', OPEN_STATES)],
            ['technician_id'], ['__count'])
        counts = {tech.id: count for tech, count in data}
        for user in self:
            user.repair_open_count = counts.get(user.id, 0)