from odoo import fields, models


class RepairSkill(models.Model):
    _name = 'repair.skill'
    _description = 'Compétence technique'

    name = fields.Char(string='Compétence', required=True)

    _name_unique = models.Constraint('unique(name)', 'Cette compétence existe déjà.')