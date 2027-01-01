import hmac
import json
import logging
from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)


class OptimappWebhookController(http.Controller):

    @http.route('/optimapp/webhook/<string:job_uuid>', type='http', auth='public', methods=['POST'], csrf=False)
    def receive_solver_result(self, job_uuid, **kwargs):
        try:
            payload = json.loads(request.httprequest.data.decode('utf-8'))
        except Exception:
            return request.make_json_response({'status': 'error', 'message': 'Invalid JSON'}, status=400)

        if not isinstance(payload, dict):
            return request.make_json_response({'status': 'error', 'message': 'Expected JSON object'}, status=400)

        token = request.httprequest.headers.get('X-WEBHOOK-TOKEN') or ''
        job = request.env['optimapp.job'].sudo().search([('job_uuid', '=', job_uuid)], limit=1)
        if not job or not job.webhook_token or not hmac.compare_digest(job.webhook_token, token):
            _logger.warning("Webhook refusé pour le job %s", job_uuid)
            return request.make_json_response({'status': 'unauthorized'}, status=401)

        if job.state != 'running':
            _logger.info("Webhook ignoré pour le job %s (statut actuel : %s)", job_uuid, job.state)
            return request.make_json_response({'status': 'already_processed'}, status=200)

        try:
            job._process_webhook_result(payload)
        except Exception:
            _logger.exception("Erreur lors du traitement du webhook pour le job %s", job_uuid)
            return request.make_json_response({'status': 'error', 'message': 'Processing failed'}, status=500)

        return request.make_json_response({'status': 'ok'}, status=200)
