/** @odoo-module **/

/** @odoo-module **/

import { Component, onMounted, onWillUnmount, useEffect, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { standardFieldProps } from "@web/views/fields/standard_field_props";


const ROUTE_COLORS = [
    "#0d6efd", // Bleu
    "#198754", // Vert
    "#dc3545", // Rouge
    "#fd7e14", // Orange
    "#6f42c1", // Violet
    "#0dcaf0", // Cyan
    "#d63384", // Rose
    "#20c997", // Turquoise
];

let nextMapId = 1;

export class RoutingMapWidget extends Component {
    static template = "optimapp_routing.RoutingMapWidget";

    props = useProps(standardFieldProps);

    setup() {
        this.wrapperId = `optimapp_map_wrapper_${nextMapId++}`;
        this.map = null;
        this.layerGroup = null;

        onMounted(async () => {
            await this.ensureLeafletLoaded();
            this.initMap();
            this.renderRoutes();
        });

        useEffect(
            () => {
                if (this.map) {
                    this.renderRoutes();
                }
            },
            () => [this.props.record.data[this.props.name]]
        );

        onWillUnmount(() => {
            if (this.map) {
                this.map.remove();
                this.map = null;
            }
        });
    }

    getWrapperEl() {
        return document.getElementById(this.wrapperId);
    }

    ensureLeafletLoaded() {
        return new Promise((resolve) => {
            if (window.L) {
                resolve();
                return;
            }
            const unpkgBase = "https://unpkg.com" + "/leaflet@1.9.4/dist/";
            if (!document.getElementById("optimapp-leaflet-css")) {
                const link = document.createElement("link");
                link.id = "optimapp-leaflet-css";
                link.rel = "stylesheet";
                link.href = unpkgBase + "leaflet.css";
                document.head.appendChild(link);
            }
            const script = document.createElement("script");
            script.src = unpkgBase + "leaflet.js";
            script.onload = () => resolve();
            document.head.appendChild(script);
        });
    }

    initMap() {
        const wrapper = this.getWrapperEl();
        if (!window.L || !wrapper) return;
        const mapEl = wrapper.querySelector(".o_optimapp_map_canvas");
        if (!mapEl) return;

        this.map = window.L.map(mapEl).setView([50.8466, 4.3528], 11);
        window.L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: '&copy; <a href="https://openstreetmap.org">OpenStreetMap</a>',
        }).addTo(this.map);
        this.layerGroup = window.L.layerGroup().addTo(this.map);
    }

    createNumberedIcon(label, color, isDepot = false) {
        const size = isDepot ? 34 : 28;
        const radius = isDepot ? "6px" : "50%";
        const sizePx = `${size}px`;
        const html = `
            <div style="
                background-color: ${color};
                color: #ffffff;
                width: ${sizePx};
                height: ${sizePx};
                border-radius: ${radius};
                display: flex;
                align-items: center;
                justify-content: center;
                font-weight: 700;
                font-size: 12px;
                border: 2px solid #ffffff;
                box-shadow: 0 2px 5px rgba(0,0,0,0.35);
            ">${label}</div>
        `;
        return window.L.divIcon({
            html,
            className: "optimapp-custom-marker",
            iconSize: [size, size],
            iconAnchor: [size / 2, size / 2],
        });
    }

    async fetchRoadGeometry(points) {
        if (points.length < 2) return null;
        try {
            const coords = points.map((p) => `${p.lng},${p.lat}`).join(";");
            const osrmHost = "https://router." + "project-osrm.org";
            const osrmPath = "/route/v1/driving/" + coords + "?overview=full&geometries=geojson";
            const resp = await fetch(osrmHost + osrmPath);
            const json = await resp.json();
            if (json.code === "Ok" && json.routes && json.routes[0]) {
                return json.routes[0].geometry.coordinates.map(([lng, lat]) => [lat, lng]);
            }
        } catch (e) {
            // Repli silencieux sur les segments directs
        }
        return null;
    }

    async renderRoutes() {
        const wrapper = this.getWrapperEl();
        if (!this.map || !this.layerGroup || !wrapper) return;
        this.layerGroup.clearLayers();

        const legendEl = wrapper.querySelector(".o_optimapp_legend");
        if (legendEl) {
            legendEl.innerHTML = "";
        }

        const rawJson = this.props.record.data[this.props.name];
        if (!rawJson) return;

        let mapData;
        try {
            mapData = JSON.parse(rawJson);
        } catch (e) {
            return;
        }

        const bounds = [];

        // 1. Marqueur du Dépôt Principal
        if (mapData.depot && mapData.depot.lat && mapData.depot.lng) {
            const dPos = [mapData.depot.lat, mapData.depot.lng];
            bounds.push(dPos);
            window.L.marker(dPos, {
                icon: this.createNumberedIcon('<i class="fa fa-home"></i>', "#212529", true),
            })
                .bindPopup(`<strong>Depot / Hub</strong><br/>${mapData.depot.name || ""}`)
                .addTo(this.layerGroup);
        }

        // 2. Tournées par Véhicule
        const vehicles = mapData.vehicles || [];
        for (let vIdx = 0; vIdx < vehicles.length; vIdx++) {
            const v = vehicles[vIdx];
            const color = ROUTE_COLORS[vIdx % ROUTE_COLORS.length];
            const stops = v.stops || [];

            if (legendEl) {
                const badge = document.createElement("span");
                badge.className = "badge";
                badge.style.backgroundColor = color;
                badge.style.color = "#fff";
                badge.textContent = `${v.name} (${stops.length})`;
                legendEl.appendChild(badge);
            }

            if (stops.length === 0) continue;

            const routeWaypoints = [];
            if (v.startDepot && v.startDepot.lat && v.startDepot.lng) {
                routeWaypoints.push({ lat: v.startDepot.lat, lng: v.startDepot.lng });
            }

            stops.forEach((s, sIdx) => {
                if (!s.lat || !s.lng) return;
                const pos = [s.lat, s.lng];
                bounds.push(pos);
                routeWaypoints.push({ lat: s.lat, lng: s.lng });

                const typeLabel = s.stopType === "PICKUP" ? "PICKUP" : "DELIVERY";
                const pairText = s.pairId ? ` [${s.pairId}]` : "";
                window.L.marker(pos, {
                    icon: this.createNumberedIcon(`#${sIdx + 1}`, color, false),
                })
                    .bindPopup(
                        `<strong>${v.name} — Stop #${sIdx + 1}</strong><br/>` +
                        `<span class="badge bg-secondary">${typeLabel}${pairText}</span><br/>` +
                        `${s.name}<br/>` +
                        `<small>${s.weightKg || 0} kg / ${s.parcelsCount || 0} col.</small>`
                    )
                    .addTo(this.layerGroup);
            });

            if (!v.openRoute && v.endDepot && v.endDepot.lat && v.endDepot.lng) {
                routeWaypoints.push({ lat: v.endDepot.lat, lng: v.endDepot.lng });
            }

            const roadCoords = await this.fetchRoadGeometry(routeWaypoints);
            if (roadCoords) {
                window.L.polyline(roadCoords, {
                    color,
                    weight: 4,
                    opacity: 0.85,
                }).addTo(this.layerGroup);
            } else {
                window.L.polyline(
                    routeWaypoints.map((p) => [p.lat, p.lng]),
                    { color, weight: 3, dashArray: "6, 8", opacity: 0.85 }
                ).addTo(this.layerGroup);
            }
        }

        if (bounds.length > 0) {
            this.map.fitBounds(bounds, { padding: [40, 40] });
        }
    }
}

registry.category("fields").add("optimapp_routing_map", {
    component: RoutingMapWidget,
});