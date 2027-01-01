from odoo import fields, models


class OptimAppProfile(models.Model):
    _name = 'optimapp.profile'
    _description = "OptimApp Optimization Profile"

    name = fields.Char(string="Profile Name", required=True)
    domain_type = fields.Selection(
        selection=[('core', 'Generic')],
        string="Business Domain",
        default='core',
        required=True
    )
    spent_limit_seconds = fields.Integer(
        string="Max Solving Time (sec)",
        default=30,
        required=True,
        help="Maximum duration allocated to the Java solver engine on the server."
    )
    simulation_mode = fields.Boolean(
        string="Simulation Mode (Sandbox)",
        default=True,
        help="If enabled, stores the solved result in the job record without automatically overwriting live Odoo data."
    )
    constraint_ids = fields.One2many(
        'optimapp.constraint',
        'profile_id',
        string="Configured Constraints"
    )

    def _build_solver_config_payload(self):
        """Builds the constraint weights and parameters dictionary for the solver API."""
        self.ensure_one()
        weights = {}
        parameters = {}
        for constraint in self.constraint_ids:
            weights[constraint.code] = constraint._get_optimapp_weight_string()
            if constraint.has_threshold:
                parameters[constraint.code] = constraint.threshold_value
        return {
            'spentLimitSeconds': self.spent_limit_seconds,
            'constraintWeights': weights,
            'constraintParameters': parameters,
        }