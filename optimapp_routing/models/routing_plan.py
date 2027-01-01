from datetime import datetime, time
from odoo import api, fields, models, _
from odoo.exceptions import UserError


class OptimappRoutingPlan(models.Model):
    _name = 'optimapp.routing.plan'
    _description = "OptimApp Route Optimization Plan"
    _inherit = ['mail.thread']
    _order = 'route_date desc, id desc'

    name = fields.Char(string="Plan Name", required=True, default=lambda self: _('New Route Plan'))
    route_date = fields.Date(string="Route Date", required=True, default=fields.Date.context_today)
    depot_partner_id = fields.Many2one(
        'res.partner',
        string="Main Depot / Hub",
        required=True,
        default=lambda self: self.env.company.partner_id,
    )
    profile_id = fields.Many2one(
        'optimapp.profile',
        string="Optimization Profile",
        required=True,
        domain=[('domain_type', '=', 'routing')],
        default=lambda self: self.env.ref('optimapp_routing.optimapp_profile_routing_default', raise_if_not_found=False),
    )

    vehicle_ids = fields.One2many('optimapp.routing.vehicle', 'plan_id', string="Vehicles / Couriers")
    stop_ids = fields.One2many('optimapp.routing.stop', 'plan_id', string="Deliveries & Pickups")

    job_id = fields.Many2one('optimapp.job', string="Last Solver Job", readonly=True)
    job_state = fields.Selection(related='job_id.state', string="Solver Status", readonly=True)
    job_score = fields.Char(related='job_id.score', string="OptimApp Score", readonly=True)

    route_map_data = fields.Text(
        string="Route Map JSON",
        compute='_compute_route_map_data',
    )

    @api.depends(
        'depot_partner_id', 'depot_partner_id.partner_latitude', 'depot_partner_id.partner_longitude',
        'vehicle_ids', 'vehicle_ids.name', 'vehicle_ids.routing_profile', 'vehicle_ids.open_route', 'vehicle_ids.start_depot_id',
        'stop_ids', 'stop_ids.vehicle_id', 'stop_ids.sequence', 'stop_ids.latitude', 'stop_ids.longitude',
        'stop_ids.stop_type', 'stop_ids.pair_code', 'stop_ids.weight_kg', 'stop_ids.parcels_count'
    )
    def _compute_route_map_data(self):
        for plan in self:
            depot_info = None
            if plan.depot_partner_id and plan.depot_partner_id.partner_latitude and plan.depot_partner_id.partner_longitude:
                depot_info = {
                    'name': plan.depot_partner_id.name,
                    'lat': plan.depot_partner_id.partner_latitude,
                    'lng': plan.depot_partner_id.partner_longitude,
                }

            vehicles_map = []
            for v in plan.vehicle_ids:
                start_p = v.start_depot_id or plan.depot_partner_id
                v_stops = plan.stop_ids.filtered(lambda s: s.vehicle_id == v).sorted(key=lambda s: (s.sequence, s.id))
                stops_list = []
                for s in v_stops:
                    if s.latitude and s.longitude:
                        stops_list.append({
                            'id': s.id,
                            'name': f"{s.name} - {s.partner_id.name}",
                            'stopType': s.stop_type,
                            'pairId': s.pair_code or None,
                            'weightKg': s.weight_kg,
                            'parcelsCount': s.parcels_count,
                            'lat': s.latitude,
                            'lng': s.longitude,
                        })

                vehicles_map.append({
                    'id': v.id,
                    'name': v.name,
                    'routingProfile': v.routing_profile or 'driving',
                    'openRoute': bool(v.open_route),
                    'startDepot': {
                        'lat': start_p.partner_latitude if start_p else None,
                        'lng': start_p.partner_longitude if start_p else None,
                    },
                    'endDepot': {
                        'lat': plan.depot_partner_id.partner_latitude if plan.depot_partner_id else None,
                        'lng': plan.depot_partner_id.partner_longitude if plan.depot_partner_id else None,
                    },
                    'stops': stops_list,
                })

            # Afficher aussi les arrêts non encore assignés dans une entrée virtuelle grise si besoin
            unassigned_stops = plan.stop_ids.filtered(lambda s: not s.vehicle_id and s.latitude and s.longitude)
            if unassigned_stops:
                vehicles_map.append({
                    'id': 0,
                    'name': _('Unassigned Stops'),
                    'routingProfile': 'driving',
                    'openRoute': True,
                    'isUnassigned': True,
                    'stops': [{
                        'id': s.id,
                        'name': f"{s.name} - {s.partner_id.name}",
                        'stopType': s.stop_type,
                        'pairId': s.pair_code or None,
                        'weightKg': s.weight_kg,
                        'parcelsCount': s.parcels_count,
                        'lat': s.latitude,
                        'lng': s.longitude,
                    } for s in unassigned_stops],
                })

            plan.route_map_data = json.dumps({
                'depot': depot_info,
                'vehicles': vehicles_map,
            })

    def action_geolocate_all(self):
        """Uses Odoo native base_geolocalize (OpenStreetMap) to geocode missing coordinates."""
        self.ensure_one()
        partners = self.depot_partner_id | self.vehicle_ids.mapped('start_depot_id') | self.stop_ids.mapped('partner_id')
        to_locate = partners.filtered(lambda p: not p.partner_latitude or not p.partner_longitude)
        if to_locate:
            to_locate.geo_localize()
        self.message_post(body=_("Geolocation checked via OpenStreetMap (%s addresses updated).") % len(to_locate))

    def action_optimize_routes(self):
        """Validates coordinates, builds the VRP payload, and submits asynchronously to Timefold."""
        self.ensure_one()
        if not self.vehicle_ids:
            raise UserError(_("Please add at least one vehicle or courier before optimizing."))
        if not self.stop_ids:
            raise UserError(_("Please add at least one stop (delivery or pickup) before optimizing."))

        # Auto-geolocate any missing GPS coordinates before building the matrix
        self.action_geolocate_all()

        if not self.depot_partner_id.partner_latitude or not self.depot_partner_id.partner_longitude:
            raise UserError(_("Main Depot '%s' could not be geolocated. Please check its street address and city.") % self.depot_partner_id.name)

        for stop in self.stop_ids:
            if not stop.latitude or not stop.longitude:
                raise UserError(_("Stop '%s' (%s) has no valid GPS coordinates.") % (stop.name, stop.partner_id.name))

        job = self.env['optimapp.job'].create({
            'name': f"{self.name} ({self.route_date})",
            'profile_id': self.profile_id.id,
            'routing_plan_id': self.id,
        })
        self.job_id = job.id

        problem_facts = job._build_routing_problem_payload(self)
        job.action_submit_to_solver('routing', problem_facts)

        return {
            'type': 'ir.actions.act_window',
            'res_model': 'optimapp.job',
            'res_id': job.id,
            'view_mode': 'form',
            'target': 'current',
        }