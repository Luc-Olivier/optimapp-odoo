from odoo import fields, models


class PlanningSlot(models.Model):
    _inherit = 'planning.slot'

    optimapp_pinned = fields.Boolean(
        string="Locked (OptimApp)",
        default=False,
        help="If checked, the solver keeps the current employee assignment for this shift untouched."
    )
    optimapp_required_skill_id = fields.Many2one(
        'hr.skill',
        string="Required Skill (OptimApp)",
        help="Skill required for an employee to be assigned to this shift during optimization."
    )