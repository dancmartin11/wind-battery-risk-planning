# Weather data and evaluation

## Data inventory

Hourly ERA5 reanalysis from [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api) uses UTC, temperature at 2 m (degrees Celsius), relative humidity at 2 m (%), rain (mm) and wind speed at 10 m (m/s). Coordinates identify grid-based estimates. The Hamilton Airport label does not imply station observations.

| Split | Site | Years | Site-hours |
| --- | --- | --- | ---: |
| training | Toronto | 2018-2022 | 43,824 |
| earlier_history | Toronto | 2013-2017 | 43,824 |
| regional | Hamilton Airport | 2018-2022 | 43,824 |
| validation | Toronto | 2023-2024 | 17,544 |

Toronto 2025 is excluded. A one-day 2024 sample checks the API schema and units. Wind thresholds use training data only.

Each annual series must contain every UTC hour in order, with the expected site, fields, units and complete measurements. Section 5.3 records filenames, requests, row counts and SHA-256 digests. From the repository root, after running Notebook 01:

```python
from pathlib import Path

from wind_battery.manifest import load_weather_split

training_weather = load_weather_split(
    manifest_path = Path('data/raw/weather/manifest.json'),
    split = 'training',
)
```

The loader reads only the selected files. A digest identifies the exact ZIP bytes. A new download may yield different ZIP bytes even with identical observations. Investigate unexpected changes before rebuilding the manifest.

## Wind persistence

Count consecutive hours at or below each Toronto training percentile. Exclude episodes touching either end of the record because their full duration is unknown.

| Percentile | m/s | Complete spells | Cross UTC midnight | Over 24 h | Longest (h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5th | 1.24 | 857 | 54 | 0 | 12 |
| 10th | 1.61 | 1,268 | 128 | 0 | 24 |
| 20th | 2.14 | 1,703 | 304 | 9 | 44 |

Across 43,824 paired hours, Pearson correlation was 0.87. Using Toronto's 10th-percentile cutoff, Toronto was low in 10.08% of hours and Hamilton in 11.01%. Among Toronto's low-wind hours, Hamilton was also low in 54.21%. This measures overlap. Sizing value remains untested.

## Wind generation and battery simulation

Notebook 02 uses 43,824 hourly Toronto training records from 2018–2022.
Estimate 30 m hub-height wind by multiplying ERA5 wind at 10 m by `(30 / 10) ** 0.14`. Apply a simplified 100 kW turbine curve with a cubic ramp from 3 to 12 m/s, rated output from 12 up to 25 m/s, and zero output below cut-in or at and above cut-out.

Hold demand at 5.294 kW, equal to 70% of mean simulated training generation. A generation shortfall occurs whenever hourly generation is below that load. Sum the power deficits over each consecutive run to obtain its energy deficit before storage. Exclude runs touching the record boundaries from the duration comparison.

| Candidate window (hours) | Complete runs exceeding it | Share of complete-run deficit energy |
| ---: | ---: | ---: |
| 24 | 342 | 70.77% |
| 48 | 132 | 43.22% |
| 72 | 57 | 25.30% |

Start each continuous dispatch run with empty storage and carry charge forward every hour. Charge from wind surplus and discharge into a generation deficit, subject to usable energy capacity and a shared 10 kW power limit. Apply 95% efficiency in each direction.

| Training case | Unmet energy (kWh) | Demand unmet | Hours with unmet load |
| --- | ---: | ---: | ---: |
| No storage | 115,945.57 | 49.97% | 27,893 |
| Illustrative 100 kWh battery | 73,303.69 | 31.60% | 16,604 |

The four-hour example checks dispatch against hand calculations. Across the training simulation, the maximum hourly grid balance residual was zero and the maximum stored-energy residual was approximately `7.1e-15 kWh`. These checks verify the implementation's arithmetic under the stated assumptions. The training comparison illustrates dispatch behavior before capacity selection and evaluation on unseen weather.

## Glossary

- **Site-hour** means one hour at one location.
- **Spell** means an uninterrupted run of hours meeting a condition.
- **Manifest** means the file identifying which archives belong to each dataset.
- **Unmet demand** means energy the turbine and battery cannot supply.
- **WGAN-GP** means Wasserstein generative adversarial network with gradient penalty.