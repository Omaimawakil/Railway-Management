ThinkSync - Jharkhand FY2025-26 SIMULATED DATASET

SCOPE
State: Jharkhand
Period: 2025-04-01 to 2026-03-31
Divisions represented:
- Ranchi Division, South Eastern Railway
- Dhanbad Division, East Central Railway
- Jharkhand corridors of Chakradharpur Division, South Eastern Railway
- Jharkhand corridors of Adra Division, South Eastern Railway

IMPORTANT
This is a SYNTHETIC / SIMULATED prototype dataset.
It is NOT actual TMS, SMMS, TDMS, COA, BDMS, train-control, or maintenance data from Indian Railways.
Real station/corridor names are used only to make the SIH prototype geographically meaningful.
Exact operational boundaries, infrastructure configuration, timings and maintenance records must be validated with Indian Railways before production use.

OFFICIAL GEOGRAPHIC REFERENCES USED TO DESIGN THE PROTOTYPE
Ranchi Division overview:
https://ser.indianrailways.gov.in/view_section.jsp?id=0,6,403,1391&lang=0

Indian Railways zones/divisions:
https://indianrailways.gov.in/railwayboard/uploads/directorate/eff_res/downloads/2021/List%20of%20Zones%20%26%20Divisions.pdf

Chakradharpur Division reference:
https://ser.indianrailways.gov.in/uploads/files/1702183095511-DISASTER%20MANAGEMENT%20BOOK%20-%20of%20CKP.pdf

Adra Division overview:
https://ser.indianrailways.gov.in/cris/uploads/files/1693295557244-04.ADRA%20DIVISION%20AT%20A%20GLANCE-DRM%20handouts%2020.7.23.docx%20-%20Google%20Docs.pdf

East Central Railway / Dhanbad locations:
https://ecr.indianrailways.gov.in/uploads/files/1752494654661-PRS.pdf

FILES
jharkhand_sections.csv
jharkhand_tms_maintenance.csv
jharkhand_smms_maintenance.csv
jharkhand_tdms_maintenance.csv
jharkhand_coa_train_movements.csv
jharkhand_goods_train_history.csv
jharkhand_resources_inventory.csv
jharkhand_block_history.csv
jharkhand_task_compatibility.csv

ROW COUNTS
Sections: 32
TMS: 2000
SMMS: 1500
TDMS: 1500
COA movements: 10000
Goods movements: 5000
Resources: 300
Block history: 3000

ML TARGETS
1. Risk classification -> severity / risk_score
2. Repair-time regression -> actual_repair_min
3. Block-overrun prediction -> overrun_flag
4. Freight forecast -> movement count by section/hour
5. CP-SAT scheduling -> combine predictions, resources, traffic, compatibility and block data

PRESENTATION WORDING
"For our prototype, we created a one-year synthetic Jharkhand railway dataset modeled around railway corridors served by Ranchi, Dhanbad, Chakradharpur and Adra divisions. It is used only for simulation and model validation; production deployment would require authorized Indian Railways data."
