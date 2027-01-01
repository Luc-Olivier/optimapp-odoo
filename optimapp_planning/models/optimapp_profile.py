from odoo import fields, models


class OptimappProfile(models.Model):
    _inherit = 'optimapp.profile'

    domain_type = fields.Selection(
        selection_add=[('planning', 'HR Planning')],
        ondelete={'planning': 'cascade'},
    )