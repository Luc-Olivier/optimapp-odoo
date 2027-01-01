import json
import requests
from odoo import api, fields, models, _
from odoo.exceptions import UserError

class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    optimapp_api_url = fields.Char(
        string="OptimApp Solver URL",
        config_parameter='optimapp_core.api_url',
        default='https://open-teck.com',
    )
    optimapp_api_key = fields.Char(
        string="SaaS API Key",
        config_parameter='optimapp_core.api_key',
    )

    optimapp_quota_company = fields.Char(string="SaaS Account", compute='_compute_optimapp_quota_info')
    optimapp_quota_summary = fields.Char(string="Monthly Compute Seconds", compute='_compute_optimapp_quota_info')
    optimapp_quota_max_seconds = fields.Integer(string="Max Duration / Job (sec)", compute='_compute_optimapp_quota_info')

    @api.depends('optimapp_api_url', 'optimapp_api_key')
    def _compute_optimapp_quota_info(self):
        ICP = self.env['ir.config_parameter'].sudo()
        raw = ICP.get_str('optimapp_core.quota_cache')
        try:
            data = json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            ICP.set_str('optimapp_core.quota_cache', '')
            data = {}
        if not isinstance(data, dict):
            ICP.set_str('optimapp_core.quota_cache', '')
            data = {}
        for rec in self:
            if data:
                rec.optimapp_quota_company = data.get('companyName', '-')
                rec.optimapp_quota_summary = _(
                    "%(remaining)s sec remaining / %(total)s sec (%(used)s sec used this month)"
                ) % {
                                                 'remaining': data.get('remainingJobs', 0),
                                                 'total': data.get('monthlyJobQuota', 0),
                                                 'used': data.get('jobsUsedThisMonth', 0),
                                             }
                rec.optimapp_quota_max_seconds = data.get('maxSecondsPerJob', 0)
            else:
                rec.optimapp_quota_company = _("Not synchronized")
                rec.optimapp_quota_summary = _('Click "Refresh Quota"')
                rec.optimapp_quota_max_seconds = 0

    def action_refresh_optimapp_quota(self):
        self.ensure_one()
        api_url = (self.optimapp_api_url or '').strip().rstrip('/')
        api_key = (self.optimapp_api_key or '').strip()

        if not api_url or not api_key:
            raise UserError(_("Please enter the Solver Engine URL and your SaaS API Key first."))

        try:
            response = requests.get(
                f"{api_url}/account/quota",
                headers={'X-API-KEY': api_key},
                timeout=10,
            )
            response.raise_for_status()
            payload = response.json()
        except Exception as e:
            raise UserError(_("Unable to retrieve OptimApp quota: %s") % str(e))

        ICP = self.env['ir.config_parameter'].sudo()
        ICP.set_str('optimapp_core.api_url', api_url)
        ICP.set_str('optimapp_core.api_key', api_key)
        ICP.set_str('optimapp_core.quota_cache', json.dumps(payload))

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _("OptimApp Quota Refreshed"),
                'message': _("%s credits remaining this month.") % payload.get('remainingJobs', 0),
                'type': 'success',
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            },
        }