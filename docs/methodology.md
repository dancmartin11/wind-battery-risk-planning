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

## Glossary

- **Site-hour** means one hour at one location.
- **Spell** means an uninterrupted run of hours meeting a condition.
- **Manifest** means the file identifying which archives belong to each dataset.
- **Unmet demand** means energy the turbine and battery cannot supply.
- **WGAN-GP** means Wasserstein generative adversarial network with gradient penalty.