import json
from markupsafe import escape
from odoo import api, fields, models, _


class OptimappJob(models.Model):
    _inherit = 'optimapp.job'

    is_planning_domain = fields.Boolean(
        compute='_compute_is_planning_domain',
    )
    planning_simulation_html = fields.Html(
        string="Simulation Preview",
        compute='_compute_planning_simulation_html',
        sanitize=False,
    )

    @api.depends('profile_id', 'profile_id.domain_type')
    def _compute_is_planning_domain(self):
        for job in self:
            job.is_planning_domain = job.profile_id.domain_type == 'planning'

    @api.depends('response_payload', 'profile_id.domain_type')
    def _compute_planning_simulation_html(self):
        for job in self:
            if job.profile_id.domain_type != 'planning' or not job.response_payload:
                job.planning_simulation_html = False
                continue

            try:
                data = json.loads(job.response_payload)
            except Exception:
                job.planning_simulation_html = False
                continue

            solution = data.get('solution') or {}
            shifts = solution.get('shifts') or []
            if not shifts:
                job.planning_simulation_html = "<p class='text-muted p-3'>No shift assignments returned in this payload.</p>"
                continue

            rows = []
            for shift in shifts:
                slot = self.env['planning.slot'].browse(shift.get('id')).exists()
                start_str = (shift.get('start') or '').replace('T', ' ')[:16]
                end_str = (shift.get('end') or '').replace('T', ' ')[11:16]
                role_name = escape(slot.role_id.name) if slot and slot.role_id else "-"
                req_skill = escape(shift.get('requiredSkill') or "-")
                emp_data = shift.get('employee') or {}
                emp_name = escape(emp_data.get('name')) if emp_data.get('name') else "<span class='text-danger'>Unassigned</span>"
                is_pinned = bool(shift.get('pinned')) or (slot and slot.optimapp_pinned)

                if is_pinned:
                    badge = "<span class='badge text-bg-secondary'>Locked (Pinned)</span>"
                elif emp_data.get('name'):
                    badge = "<span class='badge text-bg-success'>AI Proposed</span>"
                else:
                    badge = "<span class='badge text-bg-warning'>Open Slot</span>"

                rows.append(f"""
                    <tr>
                        <td><strong>{escape(start_str)} &rarr; {escape(end_str)}</strong></td>
                        <td>{role_name}</td>
                        <td>{req_skill}</td>
                        <td>{emp_name}</td>
                        <td>{badge}</td>
                    </tr>
                """)

            job.planning_simulation_html = f"""
                <div class="table-responsive mt-2">
                    <table class="table table-sm table-hover align-middle">
                        <thead class="table-light">
                            <tr>
                                <th>Shift Window</th>
                                <th>Role</th>
                                <th>Required Skill</th>
                                <th>Proposed Employee</th>
                                <th>Assignment Source</th>
                            </tr>
                        </thead>
                        <tbody>
                            {''.join(rows)}
                        </tbody>
                    </table>
                </div>
            """

    def _build_planning_problem_payload(self, slots, employees):
        """Builds the JSON payload expected by PlanningProblem and ShiftAssignment in Java."""
        valid_slots = slots.filtered(lambda s: s.start_datetime and s.end_datetime)
        leaves_by_emp = {}

        if valid_slots and employees:
            min_start = min(valid_slots.mapped('start_datetime'))
            max_end = max(valid_slots.mapped('end_datetime'))

            # Fetch validated leaves overlapping the planning window
            leaves = self.env['hr.leave'].search([
                ('state', 'in', ['confirm', 'validate1', 'validate']),
                ('employee_id', 'in', employees.ids),
                ('date_from', '<', max_end),
                ('date_to', '>', min_start),
            ])
            for leave in leaves:
                leaves_by_emp.setdefault(leave.employee_id.id, []).append({
                    'start': fields.Datetime.to_datetime(leave.date_from).strftime('%Y-%m-%dT%H:%M:%S'),
                    'end': fields.Datetime.to_datetime(leave.date_to).strftime('%Y-%m-%dT%H:%M:%S'),
                })

        # Build a reusable dictionary of serialized Employee objects by ID
        employee_map = {}
        for emp in employees:
            employee_map[emp.id] = {
                'id': emp.id,
                'name': emp.name,
                'skills': emp.employee_skill_ids.mapped('skill_id.name'),
                'unavailabilities': leaves_by_emp.get(emp.id, []),
            }

        shift_entities = []
        for slot in valid_slots:
            item = {
                'id': slot.id,
                'start': fields.Datetime.to_datetime(slot.start_datetime).strftime('%Y-%m-%dT%H:%M:%S'),
                'end': fields.Datetime.to_datetime(slot.end_datetime).strftime('%Y-%m-%dT%H:%M:%S'),
                'requiredSkill': slot.optimapp_required_skill_id.name or None,
                'pinned': bool(slot.optimapp_pinned),
            }
            if slot.optimapp_pinned and slot.employee_ids:
                emp = slot.employee_ids[:1]
                # Reuse the exact same structure (including unavailabilities) for pinned shifts
                item['employee'] = employee_map.get(emp.id) or {
                    'id': emp.id,
                    'name': emp.name,
                    'skills': emp.employee_skill_ids.mapped('skill_id.name'),
                    'unavailabilities': leaves_by_emp.get(emp.id, []),
                }
            shift_entities.append(item)

        return {
            'employees': list(employee_map.values()),
            'shifts': shift_entities,
        }

    def action_apply_solution(self):
        """Applies the shift assignments received in response_payload onto planning.slot."""
        for job in self:
            if job.profile_id.domain_type == 'planning' and job.response_payload:
                data = json.loads(job.response_payload)
                solution = data.get('solution') or {}
                shifts = solution.get('shifts') or []
                for shift in shifts:
                    slot = self.env['planning.slot'].browse(shift.get('id')).exists()
                    if not slot or slot.optimapp_pinned:
                        continue
                    employee_resource_ids = set(slot.employee_ids.mapped('resource_id').ids)
                    resource_ids = [
                        resource.id for resource in slot.resource_ids
                        if resource.id not in employee_resource_ids
                    ]
                    emp_data = shift.get('employee')
                    if emp_data and emp_data.get('id'):
                        employee = self.env['hr.employee'].browse(emp_data['id']).exists()
                        if employee and employee.resource_id:
                            if employee.resource_id.id not in resource_ids:
                                resource_ids.append(employee.resource_id.id)
                    slot.resource_ids = [(6, 0, resource_ids)]
                job.message_post(body=_("Planning assignments applied (%s shifts processed).") % len(shifts))
        return super().action_apply_solution()