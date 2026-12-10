---
name: cymbal-expedite-margin-guard
version: 1.0.0
description: Guard Cymbal Coffee Roasters gross margin by checking supplier on-time SLA %, monthly expedite surcharges, and regional MTD budget before approving expedited purchase orders.
---

# Cymbal Expedite & Supplier Margin Guard

Use this skill whenever an operator asks for a rush/expedited purchase order, supplier review, or regional spend check.

## Required Steps
1. **Check Supplier SLA & Expedite Exposure:** Call `get_supplier_sla_metrics` and verify whether the vendor is below the **95.0% on-time SLA target** (for example, Califia Farms Direct at 85.9% or Oatly Commercial Supply at 88.4%).
2. **Check Regional MTD Budget:** Call `get_executive_morning_brief` or open Spend vs Budget to verify the hub's region MTD % used.
3. **Escalation Rule:** If an expedited order increases monthly expedite surcharges above **$1,500** for a vendor OR the hub is above **80% MTD budget**, recommend a split scheduled + minimum bridge order instead of a full rush PO and flag the finance variance.
