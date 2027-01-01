{
    'name': 'OptimApp - Planning Optimization',
    'version': '20.0.1.0.0',
    'category': 'Human Resources/Planning',
    'summary': 'AI shift scheduling & constraint optimization for Odoo Planning powered by Timefold Solver',
    'description': """
        Automatically optimize Odoo Planning shifts in seconds while respecting employee skills,
        weekly working-hour regulations, and locked shifts, with a built-in human-in-the-loop simulation mode.
    """,
    'author': 'Open-Teck',
    'website': 'https://www.open-teck.com',
    'license': 'LGPL-3',
    'price': 0.0,
    'currency': 'EUR',
    'depends': [
        'optimapp_core',
        'planning',
        'hr_skills',
    ],
    'data': [
        'security/ir.access.csv',
        'data/optimapp_planning_data.xml',
        'wizards/planning_optimize_wizard_views.xml',
        'views/planning_views.xml',
    ],
    'images': [
        'static/description/banner.png',
        'static/description/optimapp_before_after.png',
        'static/description/optimapp_simulation_preview.png',
        'static/description/optimapp_3_steps.png',
        'static/description/video_thumbnail.png',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
}