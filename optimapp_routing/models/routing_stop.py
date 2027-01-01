from odoo import api, fields, models


class OptimappRoutingStop(models.Model):
    _name = 'optimapp.routing.stop'
    _description = "OptimApp Routing Stop (Delivery / Pickup)"
    _order = 'vehicle_id, sequence, id'

    plan_id = fields.Many2one('optimapp.routing.plan', string="Route Plan", required=True, ondelete='cascade')
    name = fields.Char(string="Reference / Order", required=True)
    partner_id = fields.Many2one('res.partner', string="Customer / Location", required=True)

    stop_type = fields.Selection([
        ('DELIVERY', 'Delivery'),
        ('PICKUP', 'Pickup'),
    ], string="Operation", required=True, default='DELIVERY')

    pair_code = fields.Char(
        string="Pickup & Delivery Pair ID",
        help="Enter the same reference (e.g. JOB-01) on a Pickup stop and a Delivery stop to link them point-to-point."
    )

    latitude = fields.Float(string="Latitude", digits=(10, 7), compute='_compute_coordinates', store=True, readonly=False)
    longitude = fields.Float(string="Longitude", digits=(10, 7), compute='_compute_coordinates', store=True, readonly=False)

    weight_kg = fields.Float(string="Weight (kg)", default=5.0)
    volume_m3 = fields.Float(string="Volume (m³)", default=0.05)
    parcels_count = fields.Integer(string="Parcels", default=1)

    tw_start_hour = fields.Float(string="Window Start", default=8.0)
    tw_end_hour = fields.Float(string="Window End", default=18.0)
    service_duration_min = fields.Integer(string="Service Time (min)", default=10)

    # Champs remplis par le solveur Timefold
    vehicle_id = fields.Many2one('optimapp.routing.vehicle', string="Assigned Vehicle", readonly=True)
    sequence = fields.Integer(string="Stop Order", default=10, readonly=True)
    google_maps_url = fields.Char(string="GPS Link", compute='_compute_google_maps_url')

    @api.depends('partner_id', 'partner_id.partner_latitude', 'partner_id.partner_longitude')
    def _compute_coordinates(self):
        for stop in self:
            if stop.partner_id:
                stop.latitude = stop.partner_id.partner_latitude
                stop.longitude = stop.partner_id.partner_longitude

    @api.depends('latitude', 'longitude')
    def _compute_google_maps_url(self):
        for stop in self:
            if stop.latitude and stop.longitude:
                stop.google_maps_url = f"https://google.com{stop.latitude},{stop.longitude}"
            else:
                stop.google_maps_url = False