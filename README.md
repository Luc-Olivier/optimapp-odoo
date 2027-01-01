OptimApp for Odoo 20

Decision Intelligence & Multi-Constraint Optimization for Odoo 20, powered by open-source Timefold Solver (Apache 2.0) and maintained by Open-Teck (Belgium).



Overview

OptimApp connects your Odoo 20 instance (Community or Enterprise) to a dedicated, non-blocking asynchronous optimization engine. Instead of installing heavy Java/C++ solver dependencies on your Odoo server, operational data is sent securely to dedicated high-frequency solver nodes and returned via authenticated webhooks.

Key Architectural Highlights

• Non-Blocking Async Execution: Optimization jobs run in a background queue without locking Odoo HTTP workers.
• No-Code Constraint Profiles: Toggle Hard, Medium, and Soft rules, penalty weights, and numeric thresholds directly inside Odoo 20.
• Human-in-the-Loop Simulation: Inspect exact constraint scores (0 Hard Violations) and preview proposed assignments before modifying live Odoo records.
• Zero Data Retention (GDPR): Operational payloads are processed strictly in RAM during solving and discarded immediately upon webhook delivery.

Included Modules (20.0)


Module	Technical Name	Description	Live Demo
OptimApp Core
	optimapp_core	Free foundational connector: async job queue, webhook handler, dynamic constraint profiles, and simulation framework.	—
OptimApp Planning
	optimapp_planning	Automated workforce shift scheduling (planning.slot & hr.skill), respecting leaves, weekly hour caps, and locked shifts.	Watch Demo
OptimApp Routing
	optimapp_routing	Multi-vehicle route optimization (VRP) & paired Pickup & Delivery, multi-capacities, time windows, OpenStreetMap geolocation, and interactive OWL 3 map preview.	Watch Demo

Included Modules (20.0)Exporter vers Sheets

Quick Start

1. Install the modules from the Odoo App Store (or add this repository to your Odoo 20 addons_path).
2. Generate an API key on www.open-teck.com/optimapp/signup (starts at €1/month with 300 unthrottled solver seconds included).
3. Configure Odoo 20: Go to OptimApp → Configuration → Settings, paste your API key, and run your first optimization in Simulation Mode.

Support & Links

• SaaS Portal & Subscriptions: https://www.open-teck.com/optimapp/signup
• Odoo App Store: OptimApp Modules by Open-Teck
• Maintainer: Open-Teck (Belgium)
