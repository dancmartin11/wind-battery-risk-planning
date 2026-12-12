# Wind and Battery Risk Planning

How much battery storage does a wind-powered microgrid need to meet its reliability target? This project tests whether adding synthetic weather scenarios to historical records helps a planner choose a battery capacity that performs better on unseen weather.

**Progress** | Weather collection and exploratory analysis are complete. Simulation, scenario generation and sizing are planned. No capacity recommendation is available yet.

## Why sequence length matters

At Toronto's 20th-percentile wind speed, nine complete low-wind episodes lasted longer than 24 hours. The longest lasted 44 hours. Splitting the record at midnight can hide periods when a battery has little opportunity to recharge. The next step is to measure how long simulated generation falls short of demand before choosing a scenario length.

## Reproduce the weather analysis

From the repository root in PowerShell, using Python 3.12 and VS Code with the Jupyter extension:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e . ipykernel
```

Select the virtual environment as the notebook kernel. Run [01 Weather Data](notebooks/01_weather_data.ipynb) from the first cell. The first run needs internet access to retrieve ERA5 data via the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). Subsequent runs reuse local archives.

The notebook indexes 17 annual ZIP files in `data/raw/weather/manifest.json`. Keep the manifest alongside its archives. Both are generated locally and excluded from Git.

## Planned comparison

Use Toronto 2018-2022 as the historical baseline. Compare four ways to add scenarios to that baseline.

| Additional source | Question |
| --- | --- |
| Toronto 2013-2017 | Would a longer local history suffice? |
| Hamilton Airport 2018-2022 | Does nearby weather add useful variation? |
| Resampled Toronto training blocks | Does reusing historical sequences work as well as generation? |
| Temporal WGAN-GP | Can learned sequences improve the sizing decision? |

Match the added scenario count and duration across augmented methods. Use the same turbine, battery, demand, cost assumptions and reliability target. Select the least-cost feasible candidate for each method and flag any method with no feasible candidate.

Use Toronto 2023-2024 for validation. Freeze the design before evaluating 2025. Compare battery capacity (kWh), storage cost, unmet demand (kWh) and target attainment. Carry battery charge across midnight during continuous evaluation.

See [methodology and glossary](docs/methodology.md) and [design decisions](docs/decisions.md).

## Repository layout

| Directory | Purpose |
| --- | --- |
| `data/` | Data source notes and local weather datasets |
| `docs/` | Methodology, glossary and design decisions |
| `notebooks/` | Numbered notebooks for data inspection, modeling, and evaluation |
| `src/` | Reusable Python code for weather processing, scenario generation, and battery simulation |
| `tests/` | Planned automated checks for weather processing and battery behavior |