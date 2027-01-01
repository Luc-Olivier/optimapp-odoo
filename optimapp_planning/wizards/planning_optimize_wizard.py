from odoo import fields, models, _
from odoo.exceptions import UserError


class PlanningOptimizeWizard(models.TransientModel):
    _name = 'optimapp.planning.optimize.wizard'
    _description = "Planning Optimization Wizard"

    profile_id = fields.Many2one(
        'optimapp.profile',
        string="Optimization Profile",
        domain="[('domain_type', '=', 'planning')]",
        required=True,
    )
    date_start = fields.Datetime(string="Period Start", required=True)
    date_end = fields.Datetime(string="Period End", required=True)
    employee_ids = fields.Many2many(
        'hr.employee',
        string="Included Employees",
        help="Leave empty to include all active employees with a Planning resource."
    )

    def action_launch_optimization(self):
        self.ensure_one()
        if self.date_end <= self.date_start:
            raise UserError(_("The end date must be after the start date."))

        slots = self.env['planning.slot'].search([
            ('start_datetime', '<', self.date_end),
            ('end_datetime', '>', self.date_start),
            '|',
            ('resource_ids', '=', False),
            ('resource_ids.resource_type', '=', 'user'),
        ])
        if not slots:
            raise UserError(_("No Planning shifts found within the selected period."))

        employees = self.employee_ids or self.env['hr.employee'].search([
            ('active', '=', True),
            ('resource_id', '!=', False),
        ])
        # Exclure les employés ayant un congé validé sur la période sélectionnée
        leaves = self.env['hr.leave'].search([
            ('state', '=', 'validate'),
            ('date_from', '<', self.date_end),
            ('date_to', '>', self.date_start),
        ])
        if leaves:
            employees = employees - leaves.mapped('employee_id')

        if not employees:
            raise UserError(_("No available employees found for optimization."))

        job = self.env['optimapp.job'].create({
            'name': _('Planning %s → %s') % (
                fields.Datetime.to_string(self.date_start)[:10],
                fields.Datetime.to_string(self.date_end)[:10],
            ),
            'profile_id': self.profile_id.id,
        })
        problem_facts = job._build_planning_problem_payload(slots, employees)
        job.action_submit_to_solver('planning', problem_facts)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'optimapp.job',
            'res_id': job.id,
            'view_mode': 'form',
            'target': 'current',
        }