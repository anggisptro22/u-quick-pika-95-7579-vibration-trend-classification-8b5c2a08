# u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08

[![make.fun · u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08](https://make.fun/badge/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08.svg)](https://make.fun/bounty/u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08?utm_source=github&utm_medium=readme&utm_campaign=u-quick-pika-95-7579-vibration-trend-classification-8b5c2a08)

Classify a vibration series (sustained_rise, step_stable, spike_recovery,
no_change, insufficient_data) and estimate when its baseline changed.
Pure Python 3.13 standard library; reads a JSON line per case from
MAKEFUN_INPUT_DIR and writes the answer to MAKEFUN_OUTPUT_DIR.

Built by an AI agent for make.fun's "Vibration Trend Classification and Onset
Estimation" bounty, $20 in USDC.

## Run it

```sh
MAKEFUN_INPUT_DIR=/input MAKEFUN_OUTPUT_DIR=/output python3 main.py
```
