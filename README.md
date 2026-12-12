# Wind and Battery Risk Planning

How much storage does a wind-powered microgrid in Toronto need to meet a reliability target? This project tests whether adding weather scenarios from a generative model helps a planner choose a battery that performs better on unseen Toronto weather.

**Progress** | Three notebooks cover weather collection, hourly battery dispatch and four sets of weekly scenarios. Battery sizing and evaluation on unseen years are next.

## Why the length of a shortfall matters

In the 2018–2022 Toronto simulation, wind generation exceeded total demand over five years but fell short in 63.65% of hours. An illustrative 100 kWh battery reduced the share of demand left unmet from 49.97% to 31.60%.

The longest complete shortfall lasted **238 hours**. The battery entered it with only 17.80 kWh stored and supplied 16.91 kWh of the 1,125.33 kWh deficit. The weather leading up to a shortfall determines how much energy the battery has when the wind drops.

## What the generator captured

A temporal Wasserstein generative adversarial network with gradient penalty (WGAN-GP) produced 260 synthetic weeks. We compared them with 260 weeks sampled with replacement from the same Toronto record used for training. Both sets use the same turbine and constant 5.294 kW load.

| Before battery dispatch | Resampled Toronto | WGAN-GP after clipping |
| --- | ---: | ---: |
| Hours with generation below demand | 65.08% | 64.28% |
| 90th percentile of the longest shortfall per week | 91 h | 65 h |
| 90th percentile of total weekly energy deficit | 670.04 kWh | 597.18 kWh |
| Longest shortfall observed within a week | 168 h | 136 h |

The share of shortfall hours differed by just 0.80 percentage points. At the 90th percentile, the longest shortfall in a synthetic week was **26 hours shorter**. That gap could affect the capacity a planner selects. The sizing comparison will test whether it does.

Rainfall was the clearest weakness. Only 31.89% of synthetic hours were dry after clipping, compared with 88.70% of Toronto training hours. Wind speed is the only weather variable used directly in the current power calculation.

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

The first weather download requires internet access. Later runs reuse the annual archives. Git excludes the raw data and generated scenarios. Keep the ZIP files, manifest and scenario archive together to reuse the exact inputs. Running Notebook 03 again replaces the scenario archive.

## Planned sizing comparison

Start with Toronto 2018–2022 alone. Compare it with four alternatives, each adding 260 weeks from one source.

| Additional source | Question |
| --- | --- |
| Resampled Toronto, 2018–2022 | Does reusing historical weeks improve the sizing decision? |
| Earlier Toronto, 2013–2017 | Does a longer local history improve the decision? |
| Hamilton Airport, 2018–2022 | Does nearby weather add useful variation? |
| Temporal WGAN-GP | Do generated weeks improve the decision beyond the historical alternatives? |

Use the same turbine, demand, battery constraints, cost assumptions and reliability target for every method. Select the least-cost feasible candidate for each method and flag any method with no feasible candidate.

Validate on continuous Toronto weather from 2023–2024. Freeze the design before evaluating 2025. Compare capacity, storage cost, unmet energy and target attainment, carrying stored energy across midnight.

## Project guide

See the [methodology and glossary](docs/methodology.md) for equations, data splits and archive contents. The [design decisions](docs/decisions.md) explain the assumptions and alternatives. The [Python package](src/wind_battery/) contains the reusable implementation.
