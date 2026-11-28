# Figure index (fig_en/)

All figures are script-generated and reproducible; none is hand-drawn or AI-generated.
Each figure is written twice: `.pdf` (vector, for typesetting) and `.png` (300 dpi, for preview).

## I. Sensitivity analysis — `code_04_figure_generator_english_v2.py`

| No. | File | Content | Phase |
|---|---|---|---|
| 01 | `fig_01_crane_speed.png.png` | G1 Crane travel speed | 30 heats |
| 02 | `fig_02_safety_gap.png.png` | G2 Corridor safety gap | 30 heats |
| 03 | `fig_03_seg_scale.png.png` | G3 Global duration scale | 30 heats |
| 04 | `fig_04_lf_proc.png.png` | G4 LF processing time | 30 heats |
| 05 | `fig_05_cast.png.png` | G4 Casting time | 30 heats |
| 06 | `fig_06_fleet_size.png.png` | G5 Fleet size | 30 heats |
| 07 | `fig_07_150t_participation.png.png` | G7 150-t cranes on empty returns | 30 heats |
| 08 | `fig_08_tardiness_weight.png.png` | G6 Tardiness weight | 30 heats |
| 09 | `fig_09_fine_seg_scale.png.png` | G3 Global duration scale | 75 heats |
| 10 | `fig_10_fine_lf_proc.png.png` | G4 LF processing time | 75 heats |
| 11 | `fig_11_fine_fleet_size.png.png` | G5 Fleet size | 75 heats |
| 12 | `fig_12_fine_tardiness_weight.png.png` | G6 Tardiness weight | 75 heats |

## II. Baseline comparison, Gantt charts, schematics

| No. | File | Content | Used in |
|---|---|---|---|
| 13 | `fig_13_seg_wait_compare.png` | Waiting by main-line segment (as-built vs optimised) | Results — effectiveness |
| 14 | `fig_14_per_heat_wait.png` | Waiting per heat (box plot) | Results — effectiveness |
| 15 | `fig_15_cast_delay_hist.png` | Casting-start deviation histogram | Results — punctuality |
| 16 | `fig_16_cast_delay_vs_time.png` | Casting-start deviation vs time of day | Data — plan optimism |
| 17 | `fig_17_crane_utilization.png` | Occupancy of the three 450-t cranes | Results — crane utilisation |
| 18 | `fig_18_gantt_crane.png` | Crane Gantt chart (full day + morning peak) | Results — schedule overview |
| 19 | `fig_19_gantt_facility.png` | Facility occupancy Gantt chart (seven stations) | Results — NoOverlap evidence |
| 20 | `fig_20_track_layout.png` | Track layout and crane order | Problem description |
| 21 | `fig_21_solver_pipeline.png` | Solution pipeline (L1–L5) | Algorithm |
| 22 | `fig_22_travel_gear.png` | Kinematic travel time by gear | Scenario 2 — kinematics |
| 23 | `fig_23_mc_objective.png` | Objective distribution under sampled durations | Scenario 2 — stochastic |
| 24 | `fig_24_repair_strategies.png` | Repair strategies under crane failure | Scenario 3 — disruption |

## Drawing conventions

- y-axis always starts at zero, with 12% headroom (auto-scaling once turned a 0.1% change into a dramatic swing, contradicting the 'no effect' conclusion)
- baseline grey-blue `#7f8c8d`, optimised red `#c0392b`
- bitmap 300 dpi; vector PDF embeds TrueType (`pdf.fonttype=42`)
- data source: `output/2026-10-11_cjl_v2/`, `_baseline/`, `_sweep/`
