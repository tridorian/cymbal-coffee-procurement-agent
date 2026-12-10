---
name: cymbal-equipment-sop-triage
version: 1.0.0
description: Triage commercial coffee equipment anomalies across Cymbal Coffee Roasters hubs, quantify lost-cup revenue, and verify governing Equipment SOPs (CSOP-3010, CSOP-3549, CGMP-2135) before dispatching field technicians.
---

# Cymbal Equipment & Cold-Chain SOP Triage

Use this skill whenever an operator reports chiller temperature drift, grinder RPM drops, boiler pressure oscillation, or water filtration TDS warnings.

## Required Steps
1. **Pull Live Maintenance Queue:** Call `get_preventive_maintenance_queue` (or open the Preventive Maintenance card) to read the active ticket, sensor reading, and estimated `lost_cups_per_day` / `lost_rev_usd_day`.
2. **Cross-Check Governing Equipment SOP:** Call `lookup_equipment_sop_mapping` (or `lookup_equipment_sop` on the Compliance Workbench MCP server) BEFORE recommending a technician dispatch:
   - **Grinder / Hopper (`PM-102`, `PM-106`)** -> `CSOP-3010-4.3` (Bean Hopper Finger Guard & Power Lockout)
   - **Steam Wand (`PM-104`)** -> `CSOP-3010-4.4` (25 mm Hand Clearance & Articulation O-Ring)
   - **Boiler Line (`PM-103`)** -> `CSOP-3549-4.3` (<= 1.15 bar Relief Valve & Pressurized Purge Auto-Shutoff)
   - **Cold-Chain Chiller / RO Filtration (`PM-101`, `PM-105`)** -> `CGMP-2135-6.1` (<= 5.0 C Cap & Water TDS Baseline)
3. **Require Safety Verification in Dispatch Notes:** Never dispatch a technician without citing the governing `CSOP`/`CGMP` clause ID and lockout/purge verification step.
