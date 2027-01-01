from odoo import fields, models


class OptimappRoutingVehicle(models.Model):
    _name = 'optimapp.routing.vehicle'
    _description = "OptimApp Routing Vehicle / Courier"

    plan_id = fields.Many2one('optimapp.routing.plan', string="Route Plan", required=True, ondelete='cascade')
    fleet_vehicle_id = fields.Many2one('fleet.vehicle', string="Fleet Vehicle (Optional)")
    name = fields.Char(string="Vehicle / Courier Name", required=True)
    routing_profile = fields.Selection([
        ('driving', 'Car / Van / Truck (Driving)'),
        ('bicycle', 'Cargo Bike / Bicycle (Cycling)'),
        ('foot', 'Courier on Foot (Walking)'),
    ], string="Routing Mode", required=True, default='driving')

    start_depot_id = fields.Many2one('res.partner', string="Custom Start Location")
    open_route = fields.Boolean(
        string="Open Route (No Return to Depot)",
        default=False,
        help="If checked, the courier finishes the shift at the last stop without returning to the depot."
    )

    shift_start_hour = fields.Float(string="Shift Start", default=8.0, required=True)
    shift_end_hour = fields.Float(string="Shift End", default=18.0, required=True)

    max_weight_kg = fields.Float(string="Max Weight (kg)", default=500.0)
    max_volume_m3 = fields.Float(string="Max Volume (m³)", default=4.0)
    max_parcels = fields.Integer(string="Max Parcels", default=50)

    assigned_stop_ids = fields.One2many('optimapp.routing.stop', 'vehicle_id', string="Assigned Stops", readonly=True)
    total_stops_count = fields.Integer(string="Stops", compute='_compute_route_stats')

    def _compute_route_stats(self):
        for rec in self:
            rec.total_stops_count = len(rec.assigned_stop_ids)