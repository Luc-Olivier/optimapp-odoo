from odoo import api, fields, models


class OptimAppConstraint(models.Model):
    _name = 'optimapp.constraint'
    _description = "OptimApp Constraint Rule"
    _order = 'impact_level asc, weight_value desc'

    profile_id = fields.Many2one('optimapp.profile', string="Profile", ondelete='cascade', required=True)
    name = fields.Char(string="Rule Name", required=True)
    code = fields.Char(
        string="Java Code (@ConstraintWeightOverrides)",
        required=True,
        help="Exact identifier expected by the Java ConstraintProvider."
    )
    description = fields.Text(string="Business Explanation")
    active = fields.Boolean(string="Active", default=True)
    impact_level = fields.Selection([
        ('hard', 'Mandatory (Hard)'),
        ('medium', 'High Priority (Medium)'),
        ('soft', 'Preference (Soft)')
    ], string="Impact Level", default='soft', required=True)
    weight_value = fields.Integer(string="Weight (1 to 100)", default=10, required=True)

    has_threshold = fields.Boolean(string="Has Numeric Threshold", default=False)
    threshold_value = fields.Float(string="Threshold Value", default=0.0)
    threshold_unit = fields.Char(string="Unit (e.g., hours, km)")

    def _get_optimapp_weight_string(self):
        """Converts the UI setting into the format expected by OptimApp (e.g., '50hard/0medium/0soft')."""
        self.ensure_one()
        if not self.active or self.weight_value <= 0:
            return "0hard/0medium/0soft"
        if self.impact_level == 'hard':
            return f"{self.weight_value}hard/0medium/0soft"
        if self.impact_level == 'medium':
            return f"0hard/{self.weight_value}medium/0soft"
        return f"0hard/0medium/{self.weight_value}soft"