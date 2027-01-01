import json
import uuid
import logging
import requests
import re
from markupsafe import escape
from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class OptimAppJob(models.Model):
    _name = 'optimapp.job'
    _description = "OptimApp Optimization Job"
    _inherit = ['mail.thread']
    _order = 'create_date desc'

    name = fields.Char(string="Reference", required=True, default=lambda self: _('New Job'))
    job_uuid = fields.Char(string="UUID", required=True, readonly=True, default=lambda self: str(uuid.uuid4()))
    webhook_token = fields.Char(string="Webhook Token", required=True, readonly=True, default=lambda self: str(uuid.uuid4()))

    profile_id = fields.Many2one('optimapp.profile', string="Profile Used", required=True)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('running', 'Running on Server'),
        ('simulated', 'Simulated (Pending Approval)'),
        ('done', 'Applied'),
        ('failed', 'Failed')
    ], string="Status", default='draft', tracking=True)

    score = fields.Char(string="OptimApp Score", readonly=True)
    score_explanation = fields.Text(string="Constraint Analysis", readonly=True)
    request_payload = fields.Text(string="Request JSON", readonly=True)
    response_payload = fields.Text(string="Response JSON", readonly=True)
    error_message = fields.Text(string="Error Message", readonly=True)

    def action_submit_to_solver(self, domain_endpoint, problem_facts):
        """Sends the optimization problem to the solver engine asynchronously."""
        self.ensure_one()
        ICP = self.env['ir.config_parameter'].sudo()
        api_url = (ICP.get_str('optimapp_core.api_url') or '').strip().rstrip('/')
        api_key = (ICP.get_str('optimapp_core.api_key') or '').strip()
        base_url = (ICP.get_str('web.base.url') or '').strip().rstrip('/')

        if not api_url or not api_key:
            raise UserError(_("Please configure the OptimApp API URL and API Key in Settings."))

        payload = {
            'jobId': self.job_uuid,
            'callbackUrl': f"{base_url}/optimapp/webhook/{self.job_uuid}",
            'callbackToken': self.webhook_token,
            'solverConfig': self.profile_id._build_solver_config_payload(),
            'problem': problem_facts,
        }

        self.write({
            'request_payload': json.dumps(payload, indent=2),
            'state': 'running',
            'error_message': False,
        })
        # Commit job state before HTTP call to prevent race conditions with the webhook
        self.env.cr.commit()

        try:
            response = requests.post(
                f"{api_url}/solve/{domain_endpoint}",
                json=payload,
                headers={'X-API-KEY': api_key, 'Content-Type': 'application/json'},
                timeout=10,
            )
            if response.status_code == 429:
                raise UserError(_("Your monthly OptimApp job quota has been reached. Check Settings > OptimApp."))
            response.raise_for_status()
            self._decrement_local_quota_cache()
        except UserError:
            self.write({'state': 'failed', 'error_message': _("Monthly quota exceeded (HTTP 429)")})
            self.env.cr.commit()
            raise
        except Exception as e:
            _logger.exception("Error while submitting job to OptimApp")
            self.write({'state': 'failed', 'error_message': str(e)})
            self.env.cr.commit()
            raise UserError(_("Unable to reach the OptimApp solver engine: %s") % str(e))

    def _decrement_local_quota_cache(self):
        """Locally updates the quota cache displayed in Settings > OptimApp."""
        ICP = self.env['ir.config_parameter'].sudo()
        raw = ICP.get_str('optimapp_core.quota_cache')
        if not raw:
            return
        try:
            data = json.loads(raw)
            used = int(data.get('jobsUsedThisMonth', 0)) + 1
            total = int(data.get('monthlyJobQuota', 0))
            data['jobsUsedThisMonth'] = used
            data['remainingJobs'] = max(0, total - used)
            ICP.set_str('optimapp_core.quota_cache', json.dumps(data))
        except Exception:
            # Clear invalid JSON cache to force a clean refresh
            ICP.set_str('optimapp_core.quota_cache', '')

    def _process_webhook_result(self, data):
        """Processes the JSON payload returned by the solver. Override in domain modules."""
        self.ensure_one()
        status = data.get('status')
        if status == 'FAILED':
            self.write({
                'state': 'failed',
                'error_message': data.get('errorMessage', 'Unknown solver error'),
                'response_payload': json.dumps(data, indent=2),
            })
            return

        new_state = 'simulated' if self.profile_id.simulation_mode else 'done'
        self.write({
            'state': new_state,
            'score': data.get('score'),
            'score_explanation': data.get('scoreExplanation', ''),
            'response_payload': json.dumps(data, indent=2),
        })

        if new_state == 'done':
            self.action_apply_solution()

        # Real-time notification in Odoo 20 UI
        self.env['bus.bus']._sendone(self.create_uid.partner_id, 'simple_notification', {
            'title': _('OptimApp Optimization Completed'),
            'message': _('Job %s finished with score: %s') % (self.name, self.score),
            'sticky': False,
        })

    def action_apply_solution(self):
        """Hook to implement in each domain module (optimapp_planning, etc.)."""
        self.ensure_one()
        self.state = 'done'

    score_analysis_html = fields.Html(
        string="Score Breakdown",
        compute='_compute_score_analysis_html',
        sanitize=False,
    )

    @api.depends('score', 'score_explanation', 'state')
    def _compute_score_analysis_html(self):
        for job in self:
            if not job.score:
                job.score_analysis_html = "<p class='text-muted p-3'>No optimization score available yet. Submit the job to the solver first.</p>"
                continue

            match = re.search(r'(-?\d+)hard/(-?\d+)medium/(-?\d+)soft', job.score)
            if not match:
                job.score_analysis_html = f"<div class='p-3'><strong>Raw Score:</strong> {escape(job.score)}</div>"
                continue

            hard_val = int(match.group(1))
            medium_val = int(match.group(2))
            soft_val = int(match.group(3))

            if hard_val == 0:
                hard_badge = "<span class='badge text-bg-success'>0 Violations (Feasible)</span>"
                hard_desc = "All mandatory rules (skills, working-hour caps, no overlapping shifts) are strictly respected."
            else:
                hard_badge = f"<span class='badge text-bg-danger'>{abs(hard_val)} Violation(s)</span>"
                hard_desc = "One or more mandatory constraints could not be fully satisfied with the current resources."

            if medium_val == 0:
                medium_badge = "<span class='badge text-bg-success'>100% Covered</span>"
                medium_desc = "All high-priority objectives (such as covering open shifts) are fulfilled."
            else:
                medium_badge = f"<span class='badge text-bg-warning'>{medium_val} Medium Score</span>"
                medium_desc = "Some high-priority objectives could not be completely satisfied."

            soft_badge = f"<span class='badge text-bg-info'>{soft_val} Soft Score</span>"
            soft_desc = "Reflects preference rules and workload comfort optimization across employees."

            explanation_block = ""
            if job.score_explanation:
                explanation_block = f"""
                    <div class="mt-4">
                        <h6 class="fw-bold text-muted text-uppercase small mb-2">Detailed Solver Constraint Breakdown</h6>
                        <pre class="bg-light p-3 rounded border small mb-0" style="white-space: pre-wrap;">{escape(job.score_explanation)}</pre>
                    </div>
                """

            job.score_analysis_html = f"""
                <div class="p-2">
                    <div class="row g-3">
                        <div class="col-md-4">
                            <div class="card h-100 border shadow-sm p-3">
                                <div class="d-flex justify-content-between align-items-center mb-2">
                                    <span class="fw-bold text-dark">Mandatory Rules (Hard)</span>
                                    {hard_badge}
                                </div>
                                <p class="text-muted small mb-0">{hard_desc}</p>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card h-100 border shadow-sm p-3">
                                <div class="d-flex justify-content-between align-items-center mb-2">
                                    <span class="fw-bold text-dark">Priority Objectives (Medium)</span>
                                    {medium_badge}
                                </div>
                                <p class="text-muted small mb-0">{medium_desc}</p>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card h-100 border shadow-sm p-3">
                                <div class="d-flex justify-content-between align-items-center mb-2">
                                    <span class="fw-bold text-dark">Preferences &amp; Comfort (Soft)</span>
                                    {soft_badge}
                                </div>
                                <p class="text-muted small mb-0">{soft_desc}</p>
                            </div>
                        </div>
                    </div>
                    {explanation_block}
                </div>
            """