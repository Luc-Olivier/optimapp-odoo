{
    'name': 'OptimApp - Fleet & Delivery Routing (VRP)',
    'version': '20.0.1.0.0',
    'category': 'Inventory/Delivery',
    'summary': 'AI Vehicle Routing & Pickup/Delivery optimization powered by Timefold Solver',
    'description': """
        Automatically optimize delivery routes and point-to-point Pickup & Delivery tours
        while respecting vehicle capacities (weight, volume, parcels), time windows,
        and driver shifts, with built-in OpenStreetMap geolocation and simulation mode.
    """,
    'author': 'Open-Teck',
    'website': 'https://www.open-teck.com',
    'license': 'LGPL-3',
    'price': 0.0,
    'currency': 'EUR',
    'depends': [
        'optimapp_core',
        'base_geolocalize',
        'fleet',
    ],
    'data': [
        'security/ir.access.csv',
        'data/optimapp_routing_data.xml',
        'views/routing_views.xml',
    ],
    'images': [
        'static/description/banner.png',
        'static/description/routing_before_after.png',
        'static/description/routing_simulation_preview.png',
        'static/description/optimapp_3_steps.png',
        'static/description/video_thumbnail.png',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'assets': {
        'web.assets_backend': [
            'optimapp_routing/static/src/js/routing_map_widget.js',
            'optimapp_routing/static/src/js/routing_map_widget.xml',
        ],
    },
}