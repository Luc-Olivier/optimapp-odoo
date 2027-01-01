{
    'name': 'OptimApp AI Solver Connector (Core)',
    'version': '20.0.1.0.0',
    'category': 'Productivity/Optimization',
    'summary': 'Universal async connector for the OptimApp AI & Timefold Solver engine',
    'description': """
        Core foundation module allowing Odoo 20 to configure no-code business constraints
        and communicate asynchronously with the remote Timefold Solver engine via secured webhooks.
    """,
    'author': 'Open-Teck',
    'website': 'https://www.open-teck.com',
    'license': 'LGPL-3',
    'price': 0.0,
    'currency': 'EUR',
    'depends': [
        'base',
        'mail',
        'bus',
    ],
    'data': [
        'security/ir.access.csv',  # Vérifiez si le fichier s'appelle ir.access.csv ou ir.model.access.csv
        'views/optimapp_views.xml',
    ],
    'images': [
        'static/description/banner.png',
        'static/description/optimapp_before_after.png',
        'static/description/optimapp_simulation_preview.png',
        'static/description/optimapp_3_steps.png',
        'static/description/optimapp_jobs_list.png',
        'static/description/optimapp_profile_constraints.png',
        'static/description/optimapp_profiles_list.png',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
}