# FounderLab Evaluation Summary

## Task: `contractnli_dev`

| Solver | Provider/Model | N | mean | cnli_macro_f1 | cnli_accuracy | cnli_span_f1 | cnli_false_counter_rate | grounding_rate | avg_elapsed_ms | avg_total_tokens | Log |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | openai:qwen2.5-1.5b-instruct-q4km | 18 | 24.62 | 0.17 | 0.17 | 0.40 | 0.00 | 0.56 | 48547.33 | 2458.80 | 2026-12-10T08-32-18-00-00_contractnli-dev_N44vNgUDBtvY4TpeH9ttNz.json |
| harness | openai:qwen2.5-1.5b-instruct-q4km | 18 | 29.35 | 0.34 | 0.33 | 0.25 | 0.00 | 0.89 | 85160.44 | 7030.60 | 2026-12-10T09-04-25-00-00_contractnli-dev_QxeoiyA9GBNe4fZMzYTFKE.json |
| **Delta (H - B)** | latest vs latest | - | +4.73 | +0.17 | +0.17 | -0.15 | +0.00 | +0.33 | +36613.11 | +4571.80 | - |

## Task: `contradictions_dev`

| Solver | Provider/Model | N | mean | contra_accuracy | contra_active_citation | contra_dual_source | grounding_rate | avg_elapsed_ms | avg_total_tokens | Log |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | openai:qwen2.5-1.5b-instruct-q4km | 15 | 30.93 | 0.33 | 0.27 | 1.00 | 1.00 | 12873.60 | 927.70 | 2026-12-10T08-43-30-00-00_contradictions-dev_hcKsg7WZxXtPhNzV8NrJM3.json |
| harness | openai:qwen2.5-1.5b-instruct-q4km | 15 | 17.07 | 0.20 | 0.13 | 0.80 | 0.80 | 167984.13 | 2856.20 | 2026-12-10T09-30-02-00-00_contradictions-dev_hN64x3bSZzU2Y8DacJPNDg.json |
| **Delta (H - B)** | latest vs latest | - | -13.87 | -0.13 | -0.13 | -0.20 | -0.20 | +155110.53 | +1928.50 | - |

## Task: `startup_dev`

| Solver | Provider/Model | N | mean | hard_gate_pass_rate | d1_recall_mean | d2_precision_mean | d3_synthesis_mean | d4_experiments_mean | d5_frugality_mean | avg_elapsed_ms | avg_total_tokens | Log |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | openai:qwen2.5-1.5b-instruct-q4km | 6 | 3.39 | 0.17 | 0.00 | 0.00 | 1.72 | 1.67 | 0.00 | 155684.67 | 2847.00 | 2026-12-10T08-46-47-00-00_startup-dev_L2nZ8kAYdxzNXGALAVQDRV.json |
| harness | openai:qwen2.5-1.5b-instruct-q4km | 6 | 3.51 | 0.17 | 0.62 | 0.00 | 1.22 | 1.67 | 0.00 | 102604.17 | 7883.80 | 2026-12-10T10-12-42-00-00_startup-dev_VmGRcsDGBu9WLENETPiMRX.json |
| **Delta (H - B)** | latest vs latest | - | +0.12 | +0.00 | +0.62 | +0.00 | -0.50 | +0.00 | +0.00 | -53080.50 | +5036.80 | - |

