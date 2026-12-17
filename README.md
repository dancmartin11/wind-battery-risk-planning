# Wind and Battery Risk Planning

| At a glance | |
| --- | --- |
| **Question** | Do synthetic weather scenarios help choose a smaller battery that still meets a reliability target on unseen weather? |
| **Data** | Hourly ERA5 weather via Open-Meteo: Toronto 2018 to 2025 (2023-2024 for validation, 2025 held out for the final test) and Hamilton Airport for comparison |
| **Method** | Wind power and battery dispatch simulation, a temporal WGAN-GP that generates 260 weeks of weather, and a capacity sweep against a 35% unmet-demand target |
| **Result** | Synthetic weeks cut the selected battery from 90 kWh to 75 kWh (16.7% less capacity). Both sizes met the target in 2025 and missed it in 2023-2024, and the generator reproduced rain poorly |
| **Status** | Academic study complete (December 2026) |

How much storage does a wind-powered microgrid in Toronto need to meet a reliability target? This project tests whether adding weather scenarios from a generative model helps select a battery that meets the same target with less capacity on unseen weather.

Adding synthetic weeks reduced the selected capacity from **90 kWh to 75 kWh**. Both sizes met the **35% unmet-demand target** in 2025. The 75 kWh battery left about **698 kWh** more demand unmet that year, and both sizes missed the target in 2023-2024.

## Battery sizing results

Each augmented method adds 260 weeks from one source to the same 260-week Toronto baseline. The smallest tested capacity that meets the target on its planning weeks is carried forward to both unseen periods.

| Planning method | Selected usable capacity | 2023-2024 unmet demand | 2025 unmet demand | 2025 unmet energy |
| --- | ---: | ---: | ---: | ---: |
| Toronto only | 90 kWh | 38.96% | 30.09% | 13,952.82 kWh |
| Toronto + resampled Toronto | 105 kWh | 37.68% | 28.83% | 13,367.98 kWh |
| Toronto + earlier Toronto | 90 kWh | 38.96% | 30.09% | 13,952.82 kWh |
| Toronto + Hamilton Airport | No qualifying size | N/A | N/A | N/A |
| Toronto + WGAN-GP | 75 kWh | 40.43% | 31.59% | 14,650.94 kWh |

All three sizes passed in 2025 and missed the target in 2023-2024. The WGAN-GP choice uses 16.7% less capacity than Toronto alone. Under a common cost per usable kWh, the energy-capacity cost index drops from 100 to 83.33. That index covers the modeled capacity component of the cost.

## Why the length of a shortfall matters

In the 2018-2022 Toronto simulation, generation exceeded total demand over five years and still fell short in 63.65% of hours. The longest complete shortfall lasted **238 hours**. An illustrative 100 kWh battery entered that event with only 17.80 kWh stored and delivered 16.91 kWh against a 1,125.33 kWh deficit.

Resampled Toronto and WGAN-GP had similar shortfall frequencies before dispatch. The 90th percentile of each week's longest shortfall was **91 hours** for resampled Toronto and **65 hours** for WGAN-GP. Their 90th-percentile weekly deficits were 670.04 kWh and 597.18 kWh, respectively.

## How closely the scenarios matched Toronto

The temporal Wasserstein generative adversarial network with gradient penalty (WGAN-GP) generated 260 weeks of hourly temperature, humidity, rainfall and wind. Rain was a clear weakness. After clipping, only 31.89% of synthetic hours were dry, compared with 88.70% in the training record. Wind speed drives the modeled power output.

Complete-week MMD, temperature and wind autocorrelation errors, and the cross-variable correlation error were all highest for WGAN-GP in this sample. The [diagnostics notebook](notebooks/06_scenario_diagnostics.ipynb) compares the specific scenario sets used in the sizing experiment.

## Reproduce the analysis

The reference run used Python 3.12.10 and PyTorch 2.11.0+cu128 on Windows. Run these commands in PowerShell from the repository root. The commented line is optional for compatible NVIDIA systems using the [reference PyTorch build](https://pytorch.org/get-started/previous-versions/).

```powershell
python -m venv .venv

# .\.venv\Scripts\python.exe -m pip install torch==2.11.0 --index-url https://download.pytorch.org/whl/cu128

.\.venv\Scripts\python.exe -m pip install -e ".[notebooks,training]"
```

In VS Code with the Jupyter extension, select `.venv` as the kernel. Run each notebook from the first cell in a fresh kernel. Notebook 03 uses CUDA when available and falls back to the CPU.

| Notebook | What it does |
| --- | --- |
| [01 · Historical Weather Data](notebooks/01_weather_data.ipynb) | Downloads hourly ERA5 weather through [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api), checks 17 annual archives and writes `data/raw/weather/manifest.json`. |
| [02 · Wind Generation and Battery Simulation](notebooks/02_wind_battery_simulation.ipynb) | Converts wind speed to power, measures generation shortfalls and checks hourly energy balances with and without storage. |
| [03 · Weather Scenarios](notebooks/03_weather_scenarios.ipynb) | Samples historical weeks, trains the WGAN-GP, compares weather and shortfalls, and writes `data/processed/weather_scenarios.npz`. |
| [04 · Battery Sizing](notebooks/04_battery_sizing.ipynb) | Sweeps capacity, validates the selected sizes on 2023-2024 Toronto weather and saves the sizing plan. |
| [05 · Final Evaluation](notebooks/05_final_evaluation.ipynb) | Evaluates the fixed sizes on the continuous 2025 Toronto record and compares unmet demand and relative capacity cost. |
| [06 · Scenario Diagnostics](notebooks/06_scenario_diagnostics.ipynb) | Checks complete-week distribution, autocorrelation and cross-variable correlation using the exact scenario archive used for sizing. |

The first run needs internet access for the weather downloads in Notebooks 01 and 05. Git excludes raw weather and generated outputs. Keep the annual ZIP files, `data/raw/weather/manifest.json`, `data/processed/weather_scenarios.npz` and `data/processed/battery_sizing_plan.json` together to replay the reference run. Notebook 05 caches its 2025 ZIP under `data/raw/weather/holdout/`.

To repeat the sizing run with newly generated scenarios, run Notebook 03 and then Notebook 04 to produce a matching plan. Training on different hardware or software can change the synthetic weeks and selected sizes.

## Project guide

See the [methodology and glossary](docs/methodology.md#glossary) for equations, evaluation results and terms such as MMD and autocorrelation. The [design decisions](docs/decisions.md) explain the 35% threshold, the starting-charge rule, the cost assumption and the limits of the comparison. The [Python package](src/wind_battery/) contains the reusable implementation.
