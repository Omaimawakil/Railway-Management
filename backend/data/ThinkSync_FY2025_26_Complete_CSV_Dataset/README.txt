ThinkSync FY2025-26 SIMULATED DATASET
Date range: 2025-04-01 to 2026-03-31

IMPORTANT
This is synthetic / simulated prototype data.
It is NOT extracted from Indian Railways TMS, SMMS, TDMS, COA or BDMS.
Use it for SIH prototype development, ML experimentation, demonstrations and OR-Tools scheduling.
For production, retrain/validate models using authorized Indian Railways historical data.

FILES
sections.csv - master section IDs used by all datasets
tms_maintenance.csv - Engineering / track maintenance history
smms_maintenance.csv - Signal & Telecommunication maintenance history
tdms_maintenance.csv - Traction Distribution / OHE maintenance history
coa_train_movements.csv - COA-like passenger train movement history
goods_train_history.csv - freight movement history for forecasting
resources_inventory.csv - Men / Machine / Material / Tool availability
block_history.csv - historical block performance and overrun target
task_compatibility.csv - starter compatibility/dependency rules

ROW COUNTS
TMS: 2000
SMMS: 1500
TDMS: 1500
COA: 10000
Goods: 5000
Resources: 300
Blocks: 3000

SUGGESTED ML TARGETS
Risk classification -> severity or risk_score
Repair-time regression -> actual_repair_min
Block-overrun prediction -> overrun_flag
Goods forecasting -> movement counts by section/hour
OR-Tools scheduling -> use predictions + corridor + resource + compatibility data

SYNTHETIC RELATIONSHIPS BUILT IN
- Monsoon increases some track/OHE risk.
- Older assets tend to have more failures.
- Overdue work tends to have higher risk.
- Missing machine/material/crew tends to increase repair time.
- High traffic sections tend to have more conflicts.
- Lower resource readiness increases block-overrun probability.
- Freight is more frequent in selected late-night/early-morning windows.

IMPORTANT PRESENTATION LINE
'Validated on our simulated prototype dataset.'
Do not claim this as real-world Indian Railways model accuracy.
