# Copyright 2026 Google LLC

import datetime
import os
import random
import sqlite3
from typing import Any

DB_PATH = os.getenv("DATABASE_PATH", "/tmp/cymbal_coffee.db")

def _demo_anchor_date() -> datetime.date:
    raw = os.getenv("DEMO_ANCHOR_DATE", "").strip()
    if raw:
        try:
            return datetime.date.fromisoformat(raw)
        except ValueError:
            pass
    return datetime.date.today()


STORES_SEED = [
    {
        "store_id": "downtown-flagship",
        "store_name": "Downtown Flagship (#101)",
        "region": "US West",
        "city": "San Francisco, CA",
        "address": "100 Market St",
        "status": "OPTIMAL",
        "store_manager": "Peppermint Patty",
        "monthly_budget_usd": 18500.0,
        "month_to_date_spend_usd": 8420.50,
    },
    {
        "store_id": "airport-express",
        "store_name": "SFO Terminal 2 (#102)",
        "region": "US West",
        "city": "San Francisco, CA",
        "address": "SFO Airport Gate 54",
        "status": "WARNING",
        "store_manager": "Alex Rivera",
        "monthly_budget_usd": 22000.0,
        "month_to_date_spend_usd": 12650.00,
    },
    {
        "store_id": "financial-district",
        "store_name": "Financial District (#103)",
        "region": "US West",
        "city": "San Francisco, CA",
        "address": "500 California St",
        "status": "OPTIMAL",
        "store_manager": "Marcus Chen",
        "monthly_budget_usd": 15000.0,
        "month_to_date_spend_usd": 6890.00,
    },
    {
        "store_id": "mission-roastery",
        "store_name": "Mission District Roastery (#104)",
        "region": "US West",
        "city": "San Francisco, CA",
        "address": "2200 Mission St",
        "status": "OPTIMAL",
        "store_manager": "Elena Rostova",
        "monthly_budget_usd": 25000.0,
        "month_to_date_spend_usd": 14120.00,
    },
    {
        "store_id": "union-square",
        "store_name": "Union Square Cafe (#105)",
        "region": "US West",
        "city": "San Francisco, CA",
        "address": "350 Powell St",
        "status": "OPTIMAL",
        "store_manager": "David Vance",
        "monthly_budget_usd": 17500.0,
        "month_to_date_spend_usd": 7940.00,
    },
    {
        "store_id": "toronto-king-west",
        "store_name": "Toronto King West (#201)",
        "region": "Canada & Northeast",
        "city": "Toronto, ON",
        "address": "420 King St W",
        "status": "WARNING",
        "store_manager": "Priya Nair",
        "monthly_budget_usd": 21000.0,
        "month_to_date_spend_usd": 14280.00,
    },
    {
        "store_id": "montreal-old-port",
        "store_name": "Montreal Old Port (#202)",
        "region": "Canada & Northeast",
        "city": "Montreal, QC",
        "address": "315 Rue Saint-Paul O",
        "status": "OPTIMAL",
        "store_manager": "Marc-Andre Pelletier",
        "monthly_budget_usd": 17500.0,
        "month_to_date_spend_usd": 11900.00,
    },
    {
        "store_id": "nyc-soho-flagship",
        "store_name": "NYC SoHo Flagship (#203)",
        "region": "Canada & Northeast",
        "city": "New York, NY",
        "address": "142 Mercer St",
        "status": "WARNING",
        "store_manager": "Frieda Rich",
        "monthly_budget_usd": 26000.0,
        "month_to_date_spend_usd": 21840.00,
    },
    {
        "store_id": "chicago-loop",
        "store_name": "Chicago Loop (#301)",
        "region": "US Central",
        "city": "Chicago, IL",
        "address": "125 N Wabash Ave",
        "status": "OPTIMAL",
        "store_manager": "Devon Brooks",
        "monthly_budget_usd": 19500.0,
        "month_to_date_spend_usd": 13650.00,
    },
    {
        "store_id": "austin-domain",
        "store_name": "Austin Domain (#302)",
        "region": "US Central",
        "city": "Austin, TX",
        "address": "11410 Century Oaks Ter",
        "status": "OPTIMAL",
        "store_manager": "Sofia Alvarez",
        "monthly_budget_usd": 18000.0,
        "month_to_date_spend_usd": 10440.00,
    },
    {
        "store_id": "mexico-city-roma",
        "store_name": "Mexico City Roma (#401)",
        "region": "LATAM",
        "city": "Mexico City, MX",
        "address": "Av. Alvaro Obregon 185",
        "status": "OPTIMAL",
        "store_manager": "Mateo Cruz",
        "monthly_budget_usd": 16500.0,
        "month_to_date_spend_usd": 12705.00,
    },
    {
        "store_id": "bogota-zona-t",
        "store_name": "Bogota Zona T (#402)",
        "region": "LATAM",
        "city": "Bogota, CO",
        "address": "Carrera 13 #82-45",
        "status": "OPTIMAL",
        "store_manager": "Camila Rojas",
        "monthly_budget_usd": 15000.0,
        "month_to_date_spend_usd": 9600.00,
    },
]

PRODUCTS_SEED = [
    {
        "item_key": "dark-roast-beans",
        "item_name": "Organic Dark Roast Beans",
        "category": "beans",
        "max_capacity_kg": 20.0,
        "hourly_consumption_kg": 1.2,
        "base_temp": 21.5,
        "unit_price_usd": 18.50,
        "supplier_name": "Cymbal Artisan Roasters Direct",
    },
    {
        "item_key": "espresso-blend",
        "item_name": "Signature Espresso Blend",
        "category": "beans",
        "max_capacity_kg": 20.0,
        "hourly_consumption_kg": 1.8,
        "base_temp": 22.0,
        "unit_price_usd": 22.00,
        "supplier_name": "Cymbal Artisan Roasters Direct",
    },
    {
        "item_key": "ethiopian-single-origin",
        "item_name": "Single-Origin Ethiopian Beans",
        "category": "beans",
        "max_capacity_kg": 15.0,
        "hourly_consumption_kg": 0.9,
        "base_temp": 21.0,
        "unit_price_usd": 26.50,
        "supplier_name": "Ethiopia Yirgacheffe Specialty Co.",
    },
    {
        "item_key": "colombian-medium-roast",
        "item_name": "Colombian Medium Roast Beans",
        "category": "beans",
        "max_capacity_kg": 20.0,
        "hourly_consumption_kg": 1.4,
        "base_temp": 21.8,
        "unit_price_usd": 19.80,
        "supplier_name": "Cymbal Artisan Roasters Direct",
    },
    {
        "item_key": "oat-milk",
        "item_name": "Barista Edition Oat Milk",
        "category": "milk",
        "max_capacity_kg": 20.0,
        "hourly_consumption_kg": 2.1,
        "base_temp": 3.8,
        "unit_price_usd": 3.20,
        "supplier_name": "Oatly Commercial Supply",
    },
    {
        "item_key": "whole-milk",
        "item_name": "Organic Whole Milk",
        "category": "milk",
        "max_capacity_kg": 25.0,
        "hourly_consumption_kg": 2.5,
        "base_temp": 3.5,
        "unit_price_usd": 2.80,
        "supplier_name": "Clover Sonoma Dairy",
    },
    {
        "item_key": "almond-milk",
        "item_name": "Artisanal Almond Milk",
        "category": "milk",
        "max_capacity_kg": 15.0,
        "hourly_consumption_kg": 1.1,
        "base_temp": 3.9,
        "unit_price_usd": 3.50,
        "supplier_name": "Califia Farms Direct",
    },
    {
        "item_key": "cold-brew-concentrate",
        "item_name": "Cold Brew Concentrate",
        "category": "concentrate",
        "max_capacity_kg": 30.0,
        "hourly_consumption_kg": 1.9,
        "base_temp": 2.8,
        "unit_price_usd": 14.50,
        "supplier_name": "Cymbal Cold Craft Labs",
    },
    {
        "item_key": "vanilla-syrup",
        "item_name": "Organic Vanilla Syrup",
        "category": "syrup",
        "max_capacity_kg": 10.0,
        "hourly_consumption_kg": 0.5,
        "base_temp": 20.0,
        "unit_price_usd": 12.00,
        "supplier_name": "Monin Gourmet Flavors",
    },
]


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, timeout=20.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    """Initialize database tables and seed initial store & product data if empty."""
    with get_connection() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS stores (
            store_id TEXT PRIMARY KEY,
            store_name TEXT NOT NULL,
            region TEXT DEFAULT 'US West',
            city TEXT NOT NULL,
            address TEXT NOT NULL,
            status TEXT NOT NULL,
            store_manager TEXT,
            monthly_budget_usd REAL,
            month_to_date_spend_usd REAL
        )
        """)

        # Safe schema migration for existing DB files without `region`
        store_cols = {r["name"] for r in conn.execute("PRAGMA table_info(stores)").fetchall()}
        if "region" not in store_cols:
            conn.execute("ALTER TABLE stores ADD COLUMN region TEXT DEFAULT 'US West'")

        conn.execute("""
        CREATE TABLE IF NOT EXISTS inventory_items (
            store_id TEXT NOT NULL,
            item_key TEXT NOT NULL,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            bin_id TEXT NOT NULL,
            level_percent REAL NOT NULL,
            current_weight_kg REAL NOT NULL,
            max_capacity_kg REAL NOT NULL,
            temp_celsius REAL NOT NULL,
            pressure_bar REAL NOT NULL,
            status TEXT NOT NULL,
            hourly_consumption_kg REAL NOT NULL,
            unit_price_usd REAL DEFAULT 18.50,
            supplier_name TEXT DEFAULT 'Cymbal Roasters Direct',
            PRIMARY KEY (store_id, item_key),
            FOREIGN KEY (store_id) REFERENCES stores(store_id)
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            po_number TEXT PRIMARY KEY,
            store_id TEXT NOT NULL,
            supplier TEXT NOT NULL,
            item_name TEXT NOT NULL,
            quantity_kg REAL NOT NULL,
            unit_price_usd REAL DEFAULT 18.50,
            subtotal_usd REAL DEFAULT 0.0,
            tax_usd REAL DEFAULT 0.0,
            shipping_usd REAL DEFAULT 0.0,
            total_cost_usd REAL DEFAULT 0.0,
            urgency TEXT NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL,
            eta_delivery TEXT NOT NULL,
            notes TEXT
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS sensor_telemetry_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            store_id TEXT NOT NULL,
            item_key TEXT NOT NULL,
            level_percent REAL NOT NULL,
            event_type TEXT NOT NULL,
            timestamp TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS monthly_spend_history (
            month TEXT NOT NULL,
            month_order INTEGER NOT NULL,
            region TEXT NOT NULL,
            spend_usd REAL NOT NULL,
            budget_usd REAL NOT NULL,
            expedite_usd REAL NOT NULL,
            cups_served INTEGER NOT NULL,
            PRIMARY KEY (month, region)
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS daily_consumption_history (
            day_offset INTEGER NOT NULL,
            date_label TEXT NOT NULL,
            region TEXT NOT NULL,
            beans_kg REAL NOT NULL,
            oat_milk_l REAL NOT NULL,
            cups_served INTEGER NOT NULL,
            PRIMARY KEY (day_offset, region)
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS store_onboarding (
            rollout_id TEXT PRIMARY KEY,
            store_name TEXT NOT NULL,
            region TEXT NOT NULL,
            city TEXT NOT NULL,
            stage TEXT NOT NULL,
            stage_index INTEGER NOT NULL,
            pct_complete INTEGER NOT NULL,
            iot_kit_ready INTEGER NOT NULL,
            espresso_installed INTEGER NOT NULL,
            first_roast_shipped INTEGER NOT NULL,
            barista_qa_passed INTEGER NOT NULL,
            sop_ref TEXT NOT NULL,
            target_go_live TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS supplier_metrics (
            supplier_name TEXT PRIMARY KEY,
            category TEXT NOT NULL,
            region_coverage TEXT NOT NULL,
            on_time_sla_pct REAL NOT NULL,
            avg_lead_hours REAL NOT NULL,
            unit_cost_var_pct REAL NOT NULL,
            monthly_expedite_usd REAL NOT NULL,
            monthly_spend_usd REAL NOT NULL,
            sop_ref TEXT NOT NULL,
            risk_tier TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS equipment_maintenance (
            ticket_id TEXT PRIMARY KEY,
            store_id TEXT NOT NULL,
            store_name TEXT NOT NULL,
            region TEXT NOT NULL,
            asset_name TEXT NOT NULL,
            issue_summary TEXT NOT NULL,
            metric_reading TEXT NOT NULL,
            lost_cups_per_day INTEGER NOT NULL,
            lost_rev_usd_day REAL NOT NULL,
            sop_ref TEXT NOT NULL,
            sop_title TEXT NOT NULL,
            severity TEXT NOT NULL,
            status TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS subscription_accounts (
            account_id TEXT PRIMARY KEY,
            account_name TEXT NOT NULL,
            region TEXT NOT NULL,
            shop_count INTEGER NOT NULL,
            mrr_usd REAL NOT NULL,
            consumption_delta_30d_pct REAL NOT NULL,
            overdue_ar_days INTEGER NOT NULL,
            renewal_window TEXT NOT NULL,
            risk_tier TEXT NOT NULL,
            csm_status TEXT NOT NULL
        )
        """)

        conn.execute("""
        CREATE TABLE IF NOT EXISTS ui_preferences (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """)

        # Check if stores exist
        cursor = conn.execute("SELECT COUNT(*) as cnt FROM stores")
        if cursor.fetchone()["cnt"] == 0:
            for store in STORES_SEED:
                conn.execute(
                    """
                    INSERT INTO stores (
                        store_id, store_name, region, city, address, status, store_manager, monthly_budget_usd, month_to_date_spend_usd
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        store["store_id"],
                        store["store_name"],
                        store.get("region", "US West"),
                        store["city"],
                        store["address"],
                        store["status"],
                        store.get("store_manager", "Store Manager"),
                        store.get("monthly_budget_usd", 15000.0),
                        store.get("month_to_date_spend_usd", 7500.0),
                    ),
                )

                # Seed items for each store
                for idx, prod in enumerate(PRODUCTS_SEED, start=1):
                    # Set airport-express dark-roast-beans to warning/critical baseline for demo
                    if store["store_id"] == "airport-express" and prod["item_key"] == "dark-roast-beans":
                        level_pct = 15.0
                        status = "WARNING"
                    elif store["store_id"] == "downtown-flagship" and prod["item_key"] == "dark-roast-beans":
                        level_pct = 82.0
                        status = "OPTIMAL"
                    elif store["store_id"] == "toronto-king-west" and prod["item_key"] == "oat-milk":
                        level_pct = 22.0
                        status = "WARNING"
                    elif store["store_id"] == "nyc-soho-flagship" and prod["item_key"] == "espresso-blend":
                        level_pct = 26.5
                        status = "WARNING"
                    else:
                        level_pct = round(random.uniform(45.0, 94.0), 1)
                        status = "OPTIMAL"

                    max_cap = prod["max_capacity_kg"]
                    current_wt = round((level_pct / 100.0) * max_cap, 1)
                    bin_prefix = "CONT" if prod["category"] in ("milk", "concentrate") else "BIN"
                    bin_id = f"{bin_prefix}-{store['store_id'].upper()[:4]}-{idx:02d}"

                    conn.execute(
                        """
                        INSERT INTO inventory_items (
                            store_id, item_key, item_name, category, bin_id, level_percent,
                            current_weight_kg, max_capacity_kg, temp_celsius, pressure_bar,
                            status, hourly_consumption_kg, unit_price_usd, supplier_name
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            store["store_id"],
                            prod["item_key"],
                            prod["item_name"],
                            prod["category"],
                            bin_id,
                            level_pct,
                            current_wt,
                            max_cap,
                            prod["base_temp"],
                            1.02,
                            status,
                            prod["hourly_consumption_kg"],
                            prod.get("unit_price_usd", 18.50),
                            prod.get("supplier_name", "Cymbal Roasters Direct"),
                        ),
                    )
        _seed_business_tables(conn)
        conn.commit()


def _seed_business_tables(conn: sqlite3.Connection) -> None:
    """Seed deterministic 6-month history, 14-day consumption, onboarding, SLA, maintenance & churn."""
    if conn.execute("SELECT COUNT(*) FROM monthly_spend_history").fetchone()[0] == 0:
        months = [
            ("Jul 2026", 1),
            ("Aug 2026", 2),
            ("Sep 2026", 3),
            ("Oct 2026", 4),
            ("Nov 2026", 5),
            ("Dec 2026", 6),
        ]
        regional_series = {
            "US West": [
                (82400, 98000, 1850, 142000),
                (84900, 98000, 2100, 146500),
                (88100, 98000, 2400, 151200),
                (91300, 98000, 2650, 156800),
                (94600, 98000, 3120, 162400),
                (50020, 98000, 1480, 89100),
            ],
            "Canada & Northeast": [
                (51200, 64500, 1420, 91400),
                (54800, 64500, 1680, 95200),
                (58900, 64500, 2150, 101800),
                (61400, 64500, 2490, 106500),
                (63800, 64500, 2940, 111200),
                (48020, 64500, 1890, 74300),
            ],
            "US Central": [
                (28400, 37500, 680, 52100),
                (29900, 37500, 720, 54300),
                (31200, 37500, 890, 56900),
                (33100, 37500, 950, 59400),
                (34800, 37500, 1120, 62800),
                (24090, 37500, 610, 41200),
            ],
            "LATAM": [
                (23100, 31500, 740, 48600),
                (24600, 31500, 810, 50900),
                (25900, 31500, 920, 53400),
                (27800, 31500, 1140, 56800),
                (29400, 31500, 1380, 59700),
                (22305, 31500, 840, 42900),
            ],
        }
        for region, vals in regional_series.items():
            for (m_label, m_ord), (spend, budget, exp, cups) in zip(months, vals, strict=True):
                conn.execute(
                    """
                    INSERT INTO monthly_spend_history
                    (month, month_order, region, spend_usd, budget_usd, expedite_usd, cups_served)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (m_label, m_ord, region, spend, budget, exp, cups),
                )

    if conn.execute("SELECT COUNT(*) FROM daily_consumption_history").fetchone()[0] == 0:
        base_beans = {"US West": 215.0, "Canada & Northeast": 168.0, "US Central": 96.0, "LATAM": 84.0}
        base_milk = {"US West": 340.0, "Canada & Northeast": 265.0, "US Central": 148.0, "LATAM": 112.0}
        today = _demo_anchor_date()
        for day_offset in range(-13, 1):
            d_label = (today + datetime.timedelta(days=day_offset)).strftime("%b %d")
            idx = day_offset + 13
            for region in base_beans:
                # Realistic dip in Canada & Northeast last 4 days to correlate with churn signal
                trend = 1.0 - (0.018 * max(0, idx - 8) if region == "Canada & Northeast" else -0.005 * (idx % 4))
                beans = round(base_beans[region] * trend, 1)
                milk = round(base_milk[region] * trend, 1)
                cups = round((beans * 26.5) + (milk * 4.2))
                conn.execute(
                    """
                    INSERT INTO daily_consumption_history
                    (day_offset, date_label, region, beans_kg, oat_milk_l, cups_served)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (day_offset, d_label, region, beans, milk, cups),
                )

    if conn.execute("SELECT COUNT(*) FROM store_onboarding").fetchone()[0] == 0:
        rollouts = [
            ("ROLL-204", "Toronto Harbourfront (#204)", "Canada & Northeast", "Toronto, ON", "Espresso & Grinder Install", 1, 55, 1, 1, 0, 0, "CSOP-3120-5.2", "2026-12-18", "IN_PROGRESS"),
            ("ROLL-403", "Sao Paulo Paulista (#403)", "LATAM", "Sao Paulo, BR", "First Roast Shipment", 2, 75, 1, 1, 1, 0, "CSOP-3030-3.4", "2026-12-22", "IN_PROGRESS"),
            ("ROLL-106", "Seattle Ballard (#106)", "US West", "Seattle, WA", "Barista & SOP QA", 3, 90, 1, 1, 1, 0, "CSOP-3010-4.4", "2026-12-14", "READY_FOR_GO_LIVE"),
            ("ROLL-303", "Dallas Uptown (#303)", "US Central", "Dallas, TX", "IoT Bin Kit Staging", 0, 25, 1, 0, 0, 0, "CGMP-2135-6.1", "2027-01-06", "STAGING"),
            ("ROLL-205", "Vancouver Yaletown (#205)", "US West", "Vancouver, BC", "Go-Live Approved", 4, 100, 1, 1, 1, 1, "CSOP-3010-4.3", "2026-12-11", "ACTIVE"),
        ]
        conn.executemany(
            """
            INSERT INTO store_onboarding
            (rollout_id, store_name, region, city, stage, stage_index, pct_complete,
             iot_kit_ready, espresso_installed, first_roast_shipped, barista_qa_passed,
             sop_ref, target_go_live, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rollouts,
        )

    if conn.execute("SELECT COUNT(*) FROM supplier_metrics").fetchone()[0] == 0:
        suppliers = [
            ("Oatly Commercial Supply", "Milk", "All 4 Regions", 88.4, 26.5, 4.2, 2140.0, 28400.0, "CGMP-2135-6.2", "WATCH"),
            ("Cymbal Artisan Roasters Direct", "Beans", "All 4 Regions", 97.8, 12.0, -1.5, 420.0, 64200.0, "CSOP-3510-4.1", "LOW"),
            ("Ethiopia Yirgacheffe Specialty Co.", "Beans", "US West, Canada & NE", 91.2, 34.0, 6.8, 1380.0, 18900.0, "CSOP-3510-4.3", "WATCH"),
            ("Cymbal Cold Craft Labs", "Concentrate", "US West, US Central", 96.5, 14.5, 0.4, 310.0, 22600.0, "CGMP-2135-6.3", "LOW"),
            ("Clover Sonoma Dairy", "Milk", "US West", 98.1, 9.0, -0.8, 180.0, 16400.0, "CGMP-2135-6.1", "LOW"),
            ("Califia Farms Direct", "Milk", "US West, US Central", 85.9, 29.0, 5.1, 1690.0, 12800.0, "CSOP-3510-4.3", "HIGH"),
            ("Monin Gourmet Flavors", "Syrup", "All 4 Regions", 95.4, 18.0, 1.1, 210.0, 9400.0, "CSOP-3010-4.5", "LOW"),
        ]
        conn.executemany(
            """
            INSERT INTO supplier_metrics
            (supplier_name, category, region_coverage, on_time_sla_pct, avg_lead_hours,
             unit_cost_var_pct, monthly_expedite_usd, monthly_spend_usd, sop_ref, risk_tier)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            suppliers,
        )

    if conn.execute("SELECT COUNT(*) FROM equipment_maintenance").fetchone()[0] == 0:
        tickets = [
            ("PM-101", "toronto-king-west", "Toronto King West (#201)", "Canada & Northeast", "Oat Milk Chiller #2", "Compressor thermal drift above 5.0 C cap", "6.4 C (+1.4 C)", 145, 797.50, "CGMP-2135-6.1", "Aseptic Water Filtration & Cold-Chain", "HIGH", "OPEN"),
            ("PM-102", "nyc-soho-flagship", "NYC SoHo Flagship (#203)", "Canada & Northeast", "Mazzer Burr Grinder #1", "RPM drop & burr heat warning under rush load", "1120 RPM (-18%)", 210, 1155.00, "CSOP-3010-4.3", "Bean Hopper Finger Guard & Burr Safety", "CRITICAL", "OPEN"),
            ("PM-103", "downtown-flagship", "Downtown Flagship (#101)", "US West", "La Marzocco Boiler Line B", "Boiler pressure oscillation above 1.15 bar", "1.24 bar", 120, 660.00, "CSOP-3549-4.3", "Pressurized Steam-Wand Purge & Auto-Shutoff", "HIGH", "OPEN"),
            ("PM-104", "chicago-loop", "Chicago Loop (#301)", "US Central", "Steam Wand Assembly #3", "Articulation seal wear & purge delay", "0.88 bar", 85, 467.50, "CSOP-3010-4.4", "Steam-Wand Articulation & Clearance", "MEDIUM", "OPEN"),
            ("PM-105", "mexico-city-roma", "Mexico City Roma (#401)", "LATAM", "RO Water Filtration Skid", "TDS creeping near 140 ppm threshold", "134 ppm", 65, 325.00, "CGMP-2135-6.1", "Aseptic Water Filtration Baseline", "MEDIUM", "SCHEDULED"),
            ("PM-106", "airport-express", "SFO Terminal 2 (#102)", "US West", "Hopper Level Sensor #1", "Intermittent optical read on Dark Roast", "94% confidence", 40, 220.00, "CSOP-3010-4.3", "Bean Hopper Guard & Calibration", "LOW", "OPEN"),
        ]
        conn.executemany(
            """
            INSERT INTO equipment_maintenance
            (ticket_id, store_id, store_name, region, asset_name, issue_summary, metric_reading,
             lost_cups_per_day, lost_rev_usd_day, sop_ref, sop_title, severity, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            tickets,
        )

    if conn.execute("SELECT COUNT(*) FROM subscription_accounts").fetchone()[0] == 0:
        accounts = [
            ("ACCT-NE-14", "Maple & Co. Workplaces", "Canada & Northeast", 18, 28400.0, -24.5, 38, "21 days", "HIGH", "PENDING"),
            ("ACCT-LA-09", "Condesa Hospitality Group", "LATAM", 14, 19600.0, -19.2, 29, "34 days", "HIGH", "PENDING"),
            ("ACCT-USW-03", "BayTech Campus Cafes", "US West", 26, 41200.0, -11.8, 12, "45 days", "WATCH", "PENDING"),
            ("ACCT-USC-11", "Lakeshore Coworking", "US Central", 12, 16800.0, -14.0, 19, "28 days", "WATCH", "SCHEDULED"),
            ("ACCT-NE-22", "Hudson Artisan Bakeries", "Canada & Northeast", 22, 33500.0, 6.4, 0, "112 days", "LOW", "HEALTHY"),
            ("ACCT-USW-17", "Pacific Roaster Collective", "US West", 31, 48900.0, 9.1, 0, "140 days", "LOW", "HEALTHY"),
        ]
        conn.executemany(
            """
            INSERT INTO subscription_accounts
            (account_id, account_name, region, shop_count, mrr_usd, consumption_delta_30d_pct,
             overdue_ar_days, renewal_window, risk_tier, csm_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            accounts,
        )

    if conn.execute("SELECT COUNT(*) FROM ui_preferences").fetchone()[0] == 0:
        conn.execute("INSERT INTO ui_preferences (key, value) VALUES ('theme_mode', 'dark')")


def randomize_telemetry_jitter():
    """Apply realistic IoT sensor jitter (+/- 0.2% to 1.0%) to simulate live continuous streaming telemetry."""
    with get_connection() as conn:
        items = conn.execute("SELECT store_id, item_key, level_percent, max_capacity_kg, temp_celsius FROM inventory_items").fetchall()
        for row in items:
            store_id = row["store_id"]
            item_key = row["item_key"]
            curr_lvl = row["level_percent"]
            max_cap = row["max_capacity_kg"]
            curr_temp = row["temp_celsius"]

            # Minor random fluctuation
            jitter = round(random.uniform(-0.5, 0.5), 1)
            new_lvl = max(5.0, min(100.0, curr_lvl + jitter))
            new_wt = round((new_lvl / 100.0) * max_cap, 1)

            # Recalculate status
            if new_lvl <= 15.0:
                status = "CRITICAL"
            elif new_lvl <= 30.0:
                status = "WARNING"
            else:
                status = "OPTIMAL"

            temp_jitter = round(random.uniform(-0.1, 0.1), 1)
            new_temp = round(curr_temp + temp_jitter, 1)

            conn.execute(
                """
                UPDATE inventory_items
                SET level_percent = ?, current_weight_kg = ?, status = ?, temp_celsius = ?
                WHERE store_id = ? AND item_key = ?
                """,
                (new_lvl, new_wt, status, new_temp, store_id, item_key),
            )
        conn.commit()


def get_all_stores_telemetry() -> dict[str, dict[str, Any]]:
    """Return dictionary of all stores and their bin telemetry from SQLite DB."""
    randomize_telemetry_jitter()
    with get_connection() as conn:
        stores = conn.execute("SELECT * FROM stores").fetchall()
        result = {}
        for s in stores:
            store_id = s["store_id"]
            items = conn.execute(
                "SELECT * FROM inventory_items WHERE store_id = ?", (store_id,)
            ).fetchall()

            bins = {}
            has_critical = False
            has_warning = False
            store_inventory_value = 0.0

            for item in items:
                k = item["item_key"]
                unit_price = item["unit_price_usd"] if "unit_price_usd" in item.keys() else 18.50
                supplier = item["supplier_name"] if "supplier_name" in item.keys() else "Cymbal Roasters Direct"
                curr_wt = item["current_weight_kg"]
                max_cap = item["max_capacity_kg"]
                bin_value = round(curr_wt * unit_price, 2)
                reorder_qty = round(max_cap - curr_wt, 1)
                reorder_cost = round(reorder_qty * unit_price, 2)
                store_inventory_value += bin_value

                bins[k] = {
                    "item_name": item["item_name"],
                    "category": item["category"],
                    "bin_id": item["bin_id"],
                    "level_percent": item["level_percent"],
                    "current_weight_kg": curr_wt,
                    "max_capacity_kg": max_cap,
                    "unit_price_usd": unit_price,
                    "current_value_usd": bin_value,
                    "reorder_qty_kg": reorder_qty,
                    "reorder_cost_usd": reorder_cost,
                    "supplier_name": supplier,
                    "temp_celsius": item["temp_celsius"],
                    "pressure_bar": item["pressure_bar"],
                    "status": item["status"],
                    "hourly_consumption_kg": item["hourly_consumption_kg"],
                }
                if item["status"] == "CRITICAL":
                    has_critical = True
                elif item["status"] == "WARNING":
                    has_warning = True

            overall_status = "CRITICAL" if has_critical else ("WARNING" if has_warning else "OPTIMAL")

            result[store_id] = {
                "store_name": s["store_name"],
                "region": s["region"] if "region" in s.keys() and s["region"] else "US West",
                "city": s["city"],
                "address": s["address"],
                "status": overall_status,
                "store_manager": s["store_manager"] if "store_manager" in s.keys() else "Store Manager",
                "monthly_budget_usd": s["monthly_budget_usd"] if "monthly_budget_usd" in s.keys() else 15000.0,
                "month_to_date_spend_usd": s["month_to_date_spend_usd"] if "month_to_date_spend_usd" in s.keys() else 7500.0,
                "total_inventory_value_usd": round(store_inventory_value, 2),
                "bins": bins,
                "anomalies": [],
            }
        return result


def update_sensor_level(store_id: str, item_key: str, new_level: float) -> dict[str, Any]:
    """Persist sensor update directly in SQLite DB and log event."""
    with get_connection() as conn:
        item = conn.execute(
            "SELECT * FROM inventory_items WHERE store_id = ? AND item_key = ?",
            (store_id, item_key),
        ).fetchone()

        if not item:
            return {"error": f"Item '{item_key}' not found at store '{store_id}'."}

        max_cap = item["max_capacity_kg"]
        new_wt = round((new_level / 100.0) * max_cap, 1)
        status = "CRITICAL" if new_level <= 15.0 else ("WARNING" if new_level <= 30.0 else "OPTIMAL")

        conn.execute(
            """
            UPDATE inventory_items
            SET level_percent = ?, current_weight_kg = ?, status = ?
            WHERE store_id = ? AND item_key = ?
            """,
            (new_level, new_wt, status, store_id, item_key),
        )

        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO sensor_telemetry_logs (store_id, item_key, level_percent, event_type, timestamp)
            VALUES (?, ?, ?, 'IOT_SENSOR_UPDATED', ?)
            """,
            (store_id, item_key, new_level, now_str),
        )
        conn.commit()

        return {
            "event": "IOT_SENSOR_TELEMETRY_UPDATED",
            "store_id": store_id,
            "item_name": item["item_name"],
            "new_level_percent": new_level,
            "current_weight_kg": new_wt,
            "status": status,
        }


def insert_purchase_order(po_data: dict[str, Any]) -> dict[str, Any]:
    """Persist a new Purchase Order into SQLite DB."""
    with get_connection() as conn:
        po_number = po_data.get("po_number") or f"PO-CYMBAL-{random.randint(1000, 9999)}"
        created_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn.execute(
            """
            INSERT OR REPLACE INTO purchase_orders (
                po_number, store_id, supplier, item_name, quantity_kg, urgency, status, created_at, eta_delivery, notes
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                po_number,
                po_data.get("store_id", "downtown-flagship"),
                po_data.get("supplier", "Cymbal Roasters Direct"),
                po_data.get("item_name", "Organic Dark Roast Beans"),
                float(po_data.get("quantity_kg", 40.0)),
                po_data.get("urgency", "EXPEDITED"),
                po_data.get("status", "SUBMITTED_AND_CONFIRMED"),
                created_at,
                po_data.get("eta_delivery", "Tomorrow by 08:00 AM"),
                po_data.get("notes", "Auto-generated by Cymbal Procurement Agent"),
            ),
        )
        conn.commit()

        return {
            "po_number": po_number,
            "store_id": po_data.get("store_id"),
            "supplier": po_data.get("supplier"),
            "item_name": po_data.get("item_name"),
            "quantity_kg": po_data.get("quantity_kg"),
            "status": "SUBMITTED_AND_CONFIRMED",
            "created_at": created_at,
            "eta_delivery": po_data.get("eta_delivery", "Tomorrow by 08:00 AM"),
        }


def get_purchase_orders(store_id: str | None = None) -> list[dict[str, Any]]:
    """Retrieve persisted purchase orders from SQLite DB."""
    with get_connection() as conn:
        if store_id:
            rows = conn.execute("SELECT * FROM purchase_orders WHERE store_id = ? ORDER BY created_at DESC", (store_id,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM purchase_orders ORDER BY created_at DESC").fetchall()
        return [dict(r) for r in rows]


def get_monthly_spend_history(region: str | None = None) -> list[dict[str, Any]]:
    """Return 6-month historical spend vs budget across regions."""
    with get_connection() as conn:
        if region and region.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM monthly_spend_history WHERE LOWER(region) = LOWER(?) ORDER BY month_order ASC",
                (region,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM monthly_spend_history ORDER BY month_order ASC, region ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def get_daily_consumption_history(region: str | None = None) -> list[dict[str, Any]]:
    """Return 14-day daily consumption history across regions."""
    with get_connection() as conn:
        if region and region.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM daily_consumption_history WHERE LOWER(region) = LOWER(?) ORDER BY day_offset ASC",
                (region,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM daily_consumption_history ORDER BY day_offset ASC, region ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def get_store_onboarding() -> list[dict[str, Any]]:
    """Return store onboarding & equipment provisioning pipeline."""
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM store_onboarding ORDER BY stage_index ASC, rollout_id ASC").fetchall()
        return [dict(r) for r in rows]


_ONBOARDING_STAGES = [
    ("IoT Bin Kit Staging", 25, 1, 0, 0, 0, "STAGING"),
    ("Espresso & Grinder Install", 55, 1, 1, 0, 0, "IN_PROGRESS"),
    ("First Roast Shipment", 75, 1, 1, 1, 0, "IN_PROGRESS"),
    ("Barista & SOP QA", 90, 1, 1, 1, 0, "READY_FOR_GO_LIVE"),
    ("Go-Live Approved", 100, 1, 1, 1, 1, "ACTIVE"),
]


def advance_store_onboarding(rollout_id: str) -> dict[str, Any] | None:
    """Advance an onboarding rollout one stage forward in SQLite."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM store_onboarding WHERE rollout_id = ?", (rollout_id,)
        ).fetchone()
        if not row:
            return None
        next_idx = min(len(_ONBOARDING_STAGES) - 1, int(row["stage_index"]) + 1)
        stage, pct, iot, esp, roast, qa, status = _ONBOARDING_STAGES[next_idx]
        conn.execute(
            """
            UPDATE store_onboarding
            SET stage = ?, stage_index = ?, pct_complete = ?,
                iot_kit_ready = ?, espresso_installed = ?, first_roast_shipped = ?,
                barista_qa_passed = ?, status = ?
            WHERE rollout_id = ?
            """,
            (stage, next_idx, pct, iot, esp, roast, qa, status, rollout_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM store_onboarding WHERE rollout_id = ?", (rollout_id,)
        ).fetchone()
        return dict(updated) if updated else None


def get_supplier_metrics() -> list[dict[str, Any]]:
    """Return supplier SLA & expedite margin impact metrics."""
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM supplier_metrics ORDER BY on_time_sla_pct ASC, supplier_name ASC"
        ).fetchall()
        return [dict(r) for r in rows]


def get_equipment_maintenance(region: str | None = None) -> list[dict[str, Any]]:
    """Return preventive maintenance queue with lost-cup revenue & SOP links."""
    with get_connection() as conn:
        if region and region.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM equipment_maintenance WHERE LOWER(region) = LOWER(?) ORDER BY lost_rev_usd_day DESC",
                (region,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM equipment_maintenance ORDER BY lost_rev_usd_day DESC"
            ).fetchall()
        return [dict(r) for r in rows]


def dispatch_maintenance_tech(ticket_id: str) -> dict[str, Any] | None:
    """Mark a maintenance ticket as DISPATCHED in SQLite."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM equipment_maintenance WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE equipment_maintenance SET status = 'DISPATCHED' WHERE ticket_id = ?",
            (ticket_id,),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM equipment_maintenance WHERE ticket_id = ?", (ticket_id,)
        ).fetchone()
        return dict(updated) if updated else None


def get_subscription_accounts(region: str | None = None) -> list[dict[str, Any]]:
    """Return Coffee-as-a-Service franchise subscription health & churn risk."""
    with get_connection() as conn:
        if region and region.lower() != "all":
            rows = conn.execute(
                "SELECT * FROM subscription_accounts WHERE LOWER(region) = LOWER(?) ORDER BY consumption_delta_30d_pct ASC",
                (region,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM subscription_accounts ORDER BY consumption_delta_30d_pct ASC"
            ).fetchall()
        return [dict(r) for r in rows]


def update_subscription_csm_status(account_id: str, status: str = "OUTREACH_SCHEDULED") -> dict[str, Any] | None:
    """Update CSM outreach status for an at-risk subscription account."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM subscription_accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        if not row:
            return None
        conn.execute(
            "UPDATE subscription_accounts SET csm_status = ? WHERE account_id = ?",
            (status, account_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM subscription_accounts WHERE account_id = ?", (account_id,)
        ).fetchone()
        return dict(updated) if updated else None


def get_ui_pref(key: str, default: str = "0") -> str:
    """Read a persisted UI preference from SQLite."""
    with get_connection() as conn:
        row = conn.execute("SELECT value FROM ui_preferences WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else default


def set_ui_pref(key: str, value: str) -> str:
    """Persist a UI preference in SQLite."""
    with get_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO ui_preferences (key, value) VALUES (?, ?)",
            (key, str(value)),
        )
        conn.commit()
        return str(value)


def reset_demo_database() -> dict[str, Any]:
    """Reset demo tables to clean seeded baseline without removing schema."""
    with get_connection() as conn:
        for tbl in (
            "sensor_telemetry_logs",
            "purchase_orders",
            "inventory_items",
            "stores",
            "monthly_spend_history",
            "daily_consumption_history",
            "store_onboarding",
            "supplier_metrics",
            "equipment_maintenance",
            "subscription_accounts",
        ):
            conn.execute(f"DELETE FROM {tbl}")
        conn.commit()
    init_db()
    return {"status": "DEMO_DATABASE_RESET", "stores": len(STORES_SEED)}


# Initialize DB automatically on import
init_db()
