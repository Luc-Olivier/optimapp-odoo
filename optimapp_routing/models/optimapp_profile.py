from odoo import fields, models


class OptimappProfile(models.Model):
    _inherit = 'optimapp.profile'

    domain_type = fields.Selection(
        selection_add=[('routing', 'Fleet & Delivery Routing')],
        ondelete={'routing': 'cascade'},
    )