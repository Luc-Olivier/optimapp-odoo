import json
from datetime import datetime, time, timedelta
from markupsafe import escape
from odoo import api, fields, models, _


class OptimappJob(models.Model):
    _inherit = 'optimapp.job'

    routing_plan_id = fields.Many2one('optimapp.routing.plan', string="Route Plan", ondelete='set null')
    is_routing_domain = fields.Boolean(compute='_compute_is_routing_domain')
    routing_simulation_html = fields.Html(
        string="Route Simulation Preview",
        compute='_compute_routing_simulation_html',
        sanitize=False,
    )

    @api.depends('profile_id', 'profile_id.domain_type')
    def _compute_is_routing_domain(self):
        for job in self:
            job.is_routing_domain = job.profile_id.domain_type == 'routing'

    def _float_hour_to_iso(self, base_date, float_hour):
        hours = int(float_hour)
        minutes = int(round((float_hour - hours) * 60))
        if hours >= 24:
            base_date = base_date + timedelta(days=1)
            hours = hours % 24
        dt = datetime.combine(base_date, time(hour=hours, minute=minutes))
        return dt.strftime('%Y-%m-%dT%H:%M:%S')

    def _build_routing_problem_payload(self, plan):
        """Builds the exact JSON expected by RoutingProblem, Vehicle, and Stop in Java."""
        main_depot = plan.depot_partner_id
        main_depot_loc = {
            'id': f"partner_{main_depot.id}",
            'latitude': main_depot.partner_latitude,
            'longitude': main_depot.partner_longitude,
        }

        vehicles_payload = []
        for v in plan.vehicle_ids:
            start_partner = v.start_depot_id or main_depot
            start_loc = {
                'id': f"partner_{start_partner.id}",
                'latitude': start_partner.partner_latitude,
                'longitude': start_partner.partner_longitude,
            }
            vehicles_payload.append({
                'id': v.id,
                'name': v.name,
                'routingProfile': v.routing_profile or 'driving',
                'startDepot': start_loc,
                'endDepot': main_depot_loc,
                'openRoute': bool(v.open_route),
                'shiftStart': self._float_hour_to_iso(plan.route_date, v.shift_start_hour),
                'shiftEnd': self._float_hour_to_iso(plan.route_date, v.shift_end_hour),
                'maxWeightKg': v.max_weight_kg,
                'maxVolumeM3': v.max_volume_m3,
                'maxParcels': v.max_parcels,
            })

        stops_payload = []
        for s in plan.stop_ids:
            stops_payload.append({
                'id': s.id,
                'name': f"{s.name} - {s.partner_id.name}",
                'location': {
                    'id': f"stop_{s.id}",
                    'latitude': s.latitude,
                    'longitude': s.longitude,
                },
                'stopType': s.stop_type,
                'pairId': s.pair_code or None,
                'weightKg': s.weight_kg,
                'volumeM3': s.volume_m3,
                'parcelsCount': s.parcels_count,
                'timeWindowStart': self._float_hour_to_iso(plan.route_date, s.tw_start_hour),
                'timeWindowEnd': self._float_hour_to_iso(plan.route_date, s.tw_end_hour),
                'serviceDurationSeconds': int(s.service_duration_min * 60),
            })

        return {
            'vehicles': vehicles_payload,
            'stops': stops_payload,
        }

    @api.depends('response_payload', 'profile_id.domain_type')
    def _compute_routing_simulation_html(self):
        for job in self:
            if job.profile_id.domain_type != 'routing' or not job.response_payload:
                job.routing_simulation_html = False
                continue

            try:
                data = json.loads(job.response_payload)
            except Exception:
                job.routing_simulation_html = False
                continue

            solution = data.get('solution') or {}
            vehicles = solution.get('vehicles') or []
            fallback_notice = ""
            if data.get('usedFallbackHaversine'):
                fallback_notice = "<div class='alert alert-warning py-1 px-2 small mb-2'>OSRM unavailable: distances estimated via Haversine detour factor.</div>"

            blocks = [fallback_notice]
            assigned_ids = set()

            for v in vehicles:
                v_name = escape(v.get('name') or 'Vehicle')
                v_stops = v.get('stops') or []
                if not v_stops:
                    blocks.append(f"<div class='mb-3'><strong>{v_name}</strong>: <span class='text-muted'>No stops assigned</span></div>")
                    continue

                rows = []
                for idx, s in enumerate(v_stops, start=1):
                    assigned_ids.add(s.get('id'))
                    op_badge = (
                        "<span class='badge text-bg-primary'>PICKUP</span>"
                        if s.get('stopType') == 'PICKUP'
                        else "<span class='badge text-bg-success'>DELIVERY</span>"
                    )
                    pair_info = f" <small class='text-muted'>[{escape(s.get('pairId'))}]</small>" if s.get('pairId') else ""
                    rows.append(f"""
                        <tr>
                            <td><strong>#{idx}</strong></td>
                            <td>{op_badge}{pair_info}</td>
                            <td>{escape(s.get('name') or '')}</td>
                            <td>{s.get('weightKg', 0)} kg / {s.get('parcelsCount', 0)} col.</td>
                        </tr>
                    """)

                blocks.append(f"""
                    <div class="card mb-3 border shadow-sm">
                        <div class="card-header bg-light fw-bold">{v_name} ({len(v_stops)} stops)</div>
                        <div class="table-responsive">
                            <table class="table table-sm mb-0 align-middle">
                                <thead><tr><th>Order</th><th>Type</th><th>Customer / Stop</th><th>Load</th></tr></thead>
                                <tbody>{''.join(rows)}</tbody>
                            </table>
                        </div>
                    </div>
                """)

            # Afficher les éventuels arrêts non assignés
            if job.routing_plan_id:
                unassigned = job.routing_plan_id.stop_ids.filtered(lambda s: s.id not in assigned_ids)
                if unassigned:
                    names = ", ".join(escape(u.name) for u in unassigned)
                    blocks.append(f"<div class='alert alert-danger small'><strong>Unassigned Stops ({len(unassigned)}):</strong> {names}</div>")

            job.routing_simulation_html = "".join(blocks)

    def action_apply_solution(self):
        """Applies the optimized vehicle routes and stop sequence onto optimapp.routing.stop."""
        for job in self:
            if job.profile_id.domain_type == 'routing' and job.response_payload and job.routing_plan_id:
                data = json.loads(job.response_payload)
                solution = data.get('solution') or {}
                vehicles = solution.get('vehicles') or []

                # Réinitialiser les affectations précédentes du plan
                job.routing_plan_id.stop_ids.write({'vehicle_id': False, 'sequence': 999})

                total_assigned = 0
                for v in vehicles:
                    vehicle_rec = self.env['optimapp.routing.vehicle'].browse(v.get('id')).exists()
                    if not vehicle_rec:
                        continue
                    for idx, s in enumerate(v.get('stops') or [], start=1):
                        stop_rec = self.env['optimapp.routing.stop'].browse(s.get('id')).exists()
                        if stop_rec:
                            stop_rec.write({
                                'vehicle_id': vehicle_rec.id,
                                'sequence': idx,
                            })
                            total_assigned += 1

                job.message_post(body=_("Routing solution applied (%s stops sequenced across %s vehicles).") % (
                    total_assigned, len(vehicles)
                ))
        return super().action_apply_solution()

    routing_map_data = fields.Text(
        string="Route Map JSON",
        compute='_compute_routing_map_data',
    )

    @api.depends('response_payload', 'profile_id.domain_type', 'routing_plan_id')
    def _compute_routing_map_data(self):
        for job in self:
            if job.profile_id.domain_type != 'routing' or not job.response_payload:
                job.routing_map_data = False
                continue
            try:
                data = json.loads(job.response_payload)
                solution = data.get('solution') or {}
                vehicles = solution.get('vehicles') or []

                depot_info = None
                if job.routing_plan_id and job.routing_plan_id.depot_partner_id:
                    dp = job.routing_plan_id.depot_partner_id
                    depot_info = {
                        'name': dp.name,
                        'lat': dp.partner_latitude,
                        'lng': dp.partner_longitude,
                    }

                vehicles_map = []
                for v in vehicles:
                    sd = v.get('startDepot') or {}
                    ed = v.get('endDepot') or {}
                    stops_map = []
                    for s in v.get('stops') or []:
                        loc = s.get('location') or {}
                        stops_map.append({
                            'id': s.get('id'),
                            'name': s.get('name'),
                            'stopType': s.get('stopType'),
                            'pairId': s.get('pairId'),
                            'weightKg': s.get('weightKg'),
                            'parcelsCount': s.get('parcelsCount'),
                            'lat': loc.get('latitude'),
                            'lng': loc.get('longitude'),
                        })
                    vehicles_map.append({
                        'id': v.get('id'),
                        'name': v.get('name'),
                        'openRoute': bool(v.get('openRoute')),
                        'startDepot': {'lat': sd.get('latitude'), 'lng': sd.get('longitude')},
                        'endDepot': {'lat': ed.get('latitude'), 'lng': ed.get('longitude')},
                        'stops': stops_map,
                    })

                job.routing_map_data = json.dumps({
                    'depot': depot_info,
                    'vehicles': vehicles_map,
                })
            except Exception:
                job.routing_map_data = False