# Weather data and evaluation

The experiment follows one hypothetical microgrid in Toronto. It measures three quantities at different stages of the analysis.

| Quantity | When it is measured | Meaning |
| --- | --- | --- |
| Low-wind spell | Before the turbine model | Consecutive hours at or below a wind-speed threshold. |
| Generation shortfall | Before battery dispatch | Wind generation falls below the reference load. The energy deficit sums the missing energy over those hours. |
| Unmet demand | After battery dispatch | Energy that wind generation and the battery together cannot supply. |

The weekly scenario comparisons measure generation shortfalls. The final sizing comparison will measure unmet demand.

## 1. Weather records

[Notebook 01](../notebooks/01_weather_data.ipynb) retrieves hourly ERA5 reanalysis through the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). The Toronto and Hamilton Airport coordinates identify points in a gridded weather product. Both series use UTC.

| Manifest split | Site | Years | Site-hours | Use |
| --- | --- | --- | ---: | --- |
| `training` | Toronto | 2018–2022 | 43,824 | Fit preprocessing and the generator, define demand and resample weeks |
| `earlier_history` | Toronto | 2013–2017 | 43,824 | Compare a longer local history |
| `regional` | Hamilton Airport | 2018–2022 | 43,824 | Compare nearby weather on matching dates |
| `validation` | Toronto | 2023–2024 | 17,544 | Reserve for validation |

One site-hour is one hour at one location. A one-day sample from 2024 checks the API schema and units. The training statistics and model fit use Toronto 2018–2022 only. The current manifest excludes Toronto 2025, which is reserved for the final evaluation.

### Archive checks

Each site-year must contain every UTC hour in order, with the expected site, fields, units and complete measurements. Section 5.3 of Notebook 01 writes the filenames, requests, row counts and SHA-256 digests of 17 annual ZIP files to `data/raw/weather/manifest.json`.

After running Notebook 01, a separate Python process can load a split from the repository root.

```python
from pathlib import Path

from wind_battery.manifest import load_weather_split

training_weather = load_weather_split(
    manifest_path = Path('data/raw/weather/manifest.json'),
    split = 'training'
)
```

The [loader](../src/wind_battery/manifest.py) checks the selected archives against the manifest. A digest identifies the exact ZIP bytes. A fresh download can produce different bytes even when the observations agree.

### Wind persistence

The wind-speed thresholds come from the Toronto training record at 10 m. A complete spell has a visible start and end within that record. Spells touching either boundary are excluded from the duration statistics.

| Training percentile | Threshold (m/s) | Complete spells | Crossed UTC midnight | Longer than 24 h | Longest (h) |
| --- | ---: | ---: | ---: | ---: | ---: |
| 5th | 1.24 | 857 | 54 | 0 | 12 |
| 10th | 1.61 | 1,268 | 128 | 0 | 24 |
| 20th | 2.14 | 1,703 | 304 | 9 | 44 |

Across 43,824 paired hours, the Pearson correlation between Toronto and Hamilton wind speeds was 0.87. With Toronto's 10th-percentile threshold applied to both sites, 10.08% of Toronto hours and 11.01% of Hamilton hours qualified as low wind. Hamilton was also at or below the threshold during 54.21% of Toronto's low-wind hours.

## 2. Wind generation and battery dispatch

[Notebook 02](../notebooks/02_wind_battery_simulation.ipynb) applies the [wind model](../src/wind_battery/wind.py) to the continuous Toronto training record. Wind speed at the 30 m hub is the 10 m speed multiplied by `(30 / 10) ** 0.14`, approximately 1.1663.

| Hub-height wind speed v (m/s) | Modeled electrical output (kW) |
| --- | --- |
| Below 3 | 0 |
| 3 ≤ v < 12 | `100 * (v**3 - 3**3) / (12**3 - 3**3)` |
| 12 ≤ v < 25 | 100 |
| 25 or higher | 0 |

Mean training output was 7.563 kW. The constant reference load is 70% of the unrounded mean, approximately **5.294 kW**. All scenario sources use that same load. For each one-hour interval, multiply `max(demand_kw - generation_kw, 0)` by one hour to get the energy deficit in kWh.

Generation fell below demand in 27,893 hours (63.65%). There were 1,529 complete shortfall runs. The longest lasted 238 hours. The duration comparison below counts the entire deficit of runs longer than each threshold, including hours before they crossed it.

| Duration threshold | Complete runs longer than threshold | Share of all complete-run deficit energy |
| ---: | ---: | ---: |
| 24 h | 342 | 70.77% |
| 48 h | 132 | 43.22% |
| 72 h | 57 | 25.30% |

### Dispatch and energy accounting

The [battery simulator](../src/wind_battery/battery.py) starts each continuous run empty. Wind first serves demand. Surplus charges the battery until it reaches its energy capacity or the 10 kW charging limit. Any remaining surplus is curtailed. During a shortfall, the battery discharges up to the deficit, its available energy and the 10 kW discharge limit.

Charging and discharging are measured on the grid side. Each direction is 95% efficient. In kWh, the hourly update is `ending_storage = starting_storage + 0.95 * charge - discharge / 0.95`. The end of one hour supplies the starting value for the next, including at midnight.

| Training case | Unmet energy (kWh) | Share of demand unmet | Hours with unmet load |
| --- | ---: | ---: | ---: |
| No storage | 115,945.57 | 49.97% | 27,893 |
| Illustrative 100 kWh battery | 73,303.69 | 31.60% | 16,604 |

The unmet share divides total unmet energy by total demand. The hourly count uses a tolerance of `1e-9 kW` to exclude rounding noise.

A four-hour example checks charging, discharge and capacity limits. Across the training record, the maximum absolute hourly residual was zero for the grid balance and approximately `7.1e-15 kWh` for stored energy. The 100 kWh battery lost 4,606.74 kWh through conversion. During the longest shortfall it supplied 16.91 kWh, leaving 1,108.42 kWh unmet.

## 3. Weekly weather scenarios

[Notebook 03](../notebooks/03_weather_scenarios.ipynb) uses [contiguous windows](../src/wind_battery/scenarios.py) within each source record. Each window contains consecutive hourly values from one site and split. A daily stride starts a new window every 24 hours.

| Window length | Complete windows with daily starts | Complete non-overlapping windows |
| ---: | ---: | ---: |
| 24 h | 1,826 | 1,826 |
| 48 h | 1,825 | 913 |
| 72 h | 1,824 | 608 |
| 168 h | 1,820 | 260 |
| 336 h | 1,813 | 130 |

The selected 168-hour windows give a training array of shape `(1820, 168, 4)`. Adjacent windows share six days. The 1,820 starts span 1 January 2018 through 25 December 2022 at 00:00 UTC.

### Preprocessing

The feature order stays fixed throughout extraction, training, decoding and export.

| Position | Variable | Physical unit |
| ---: | --- | --- |
| 0 | `temperature_2m` | °C |
| 1 | `relative_humidity_2m` | % |
| 2 | `rain` | mm in the hour |
| 3 | `wind_speed_10m` | m/s |

The rainfall analysis separates dry hours from positive amounts. In the training record, 88.70% of hours were dry. Across 4,953 wet hours, the median was 0.40 mm, the 90th percentile was 1.70 mm, the 99th percentile was 4.10 mm and the maximum was 9.50 mm.

Apply `log1p` to rain, then subtract each feature's training mean and divide by its population standard deviation (`ddof = 0`). Fit both statistics on the 43,824 original hours so each hour contributes once. Extract standardized training windows as `float32`. Historical comparisons retain their original physical units.

### Matched historical samples

The Toronto sample draws 260 weeks with replacement from 1,820 starts using NumPy seed 0. Earlier Toronto and Hamilton use the same sampled positions. Hamilton shares the Toronto training dates. Earlier Toronto uses the corresponding positions in its own five-year record.

Each historical set contains 238 distinct starts among 260 draws. Repeats and overlap mean that 43,680 hourly entries per set can represent fewer distinct source hours.

## 4. Temporal WGAN-GP

The [PyTorch implementation](../src/wind_battery/wgan.py) trains a Wasserstein generative adversarial network with gradient penalty (WGAN-GP). The critic sees two types of input. A real example is a standardized week from Toronto training weather. A generated example is a week produced from random noise. Each example has 168 hours and four features.

### Architecture

- The generator projects 64 independent standard normal draws into 64 channels at 21 time steps. Three one-dimensional transposed convolutions double the time axis from 21 to 42, 84 and 168 steps. Hidden layers use ReLU. The final layer outputs four unrestricted standardized values per hour.
- The critic uses three one-dimensional convolutions to reduce 168 time steps to 21. Dense layers combine features across the week and produce one unrestricted score. Hidden layers use LeakyReLU with a negative slope of 0.2. A higher score means the critic ranks that week more favourably. The score has no probability interpretation.

### Objectives and training

Following [Gulrajani et al. (2017), Algorithm 1](https://proceedings.neurips.cc/paper_files/paper/2017/file/892c3b1c6dccd52936e27cbd0ff683d6-Paper.pdf#page=4), the critic and generator minimize separate objectives. The scores below are batch means.

```text
critic_loss    = generated_score - real_score + 10 * gradient_penalty
generator_loss = -generated_score
score_gap      = 10 * gradient_penalty - critic_loss
```

The penalty uses one random interpolation weight per real/generated pair of weeks. For each interpolated week, compute the gradient of the critic's score with respect to all hourly inputs. The unweighted penalty is the batch mean of the squared difference between the gradient's Euclidean norm and 1.

During a critic update the generator supplies weeks without tracking gradients. During a generator update the critic's parameters stay fixed while gradients flow through its score to the generator. The generator update uses fresh noise.

| Setting | Reference run |
| --- | --- |
| Seed | 0 |
| Batch size | 32, including a smaller final batch |
| Optimizers | Adam for both networks, learning rate 0.0001, betas (0.0, 0.9) |
| Update schedule | 5 critic steps per generator step, counted across epochs |
| Training budget | 50 epochs, 57 batches per epoch |
| Completed updates | 2,850 critic and 570 generator updates |

Section 4.2 checks one update cycle. Section 4.3 initializes fresh models and optimizers and reuses the training tensor and shuffle generator from that check. The check advances the shuffle generator. Run Sections 4.2 and 4.3 in order from a fresh kernel to reproduce the sequence of draws.

The epoch means are averages over updates. The observed-minus-generated score gap narrowed from 33.77 to 14.85 and the unweighted penalty fell from 0.820 to 0.266. Generator loss rose from 0.057 at epoch 40 to 6.096 at epoch 50. The critic changes during training, so those scores alone cannot identify the best epoch. The exported scenarios use epoch 50.

## 5. Scenario diagnostics

### Decoding and bounds

Generation uses a separate PyTorch random generator seeded with 0. The trained generator runs in evaluation mode. Reverse standardization in feature order, apply `expm1` to rain and check that all values are finite. Count violations before clipping a copy of the decoded array.

| Rule | Affected hours out of 43,680 | Share | Correction |
| --- | ---: | ---: | --- |
| Rain below 0 mm | 13,928 | 31.89% | Set to 0 mm |
| Relative humidity outside 0–100% | 1,378 | 3.15% | Set to the nearer boundary |
| Wind speed below 0 m/s | 754 | 1.73% | Set to 0 m/s |

Temperature remains unchanged. One hour can violate more than one rule. The notebook keeps the decoded values in memory and exports the corrected copy.

### Hourly weather

The empirical cumulative distribution plots show the share of hours at or below each value. Dry and calm hours use exact zeros. Rainfall percentiles use only hours with positive rainfall.

| Source | Dry hours | Wet-hour P99 (mm) | Calm hours | Wind P10 (m/s) | Median wind (m/s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Toronto training | 88.70% | 4.10 | <0.01% | 1.61 | 3.50 |
| Resampled Toronto | 89.20% | 4.50 | <0.01% | 1.57 | 3.43 |
| WGAN-GP after clipping | 31.89% | 0.41 | 1.73% | 1.39 | 3.56 |

The synthetic median wind speed was close to the training median. The generator produced rain too often and understated heavy rainfall. Clipping added exact zeros to both rain and wind. The two historical calm-hour percentages round to 0.00% in the notebook.

### Shortfalls within each week

Apply the same turbine and training-derived demand to every week. Count consecutive shortfall hours separately within each window. Sum the energy deficit across **all** shortfall hours in the week, including separate runs. P90 is the 90th percentile across the 260 weekly values. Interpolation can produce a fractional percentile even though every run lasts a whole number of hours.

| Source | Shortfall hours | P90 longest run (h) | Maximum run (h) | P90 weekly deficit (kWh) |
| --- | ---: | ---: | ---: | ---: |
| Resampled Toronto | 65.08% | 91.0 | 168 | 670.04 |
| Earlier Toronto | 62.72% | 89.1 | 168 | 649.52 |
| Hamilton Airport | 70.88% | 113.1 | 168 | 732.81 |
| WGAN-GP after clipping | 64.28% | 65.0 | 136 | 597.18 |

The exceedance plots show the share of weeks at or above each duration or energy threshold. Each historical set contained at least one full week of shortfall. A run reaching a window boundary may continue beyond it. The largest synthetic run in this sample lasted 136 hours.

Relative to resampled Toronto, the synthetic P90 was 26 hours lower for the longest weekly run and 72.86 kWh lower for weekly deficit. These percentiles can describe different weeks.

## 6. Inputs to battery sizing

Section 6.1 of Notebook 03 writes `data/processed/weather_scenarios.npz`. Each weather array has shape `(260, 168, 4)` in physical units. Each row along the first axis is one scenario.

| Array key | Source | UTC start key |
| --- | --- | --- |
| `resampled_toronto` | Toronto training weeks | `resampled_toronto_start_utc` |
| `earlier_toronto` | Earlier Toronto weeks | `earlier_toronto_start_utc` |
| `hamilton_airport` | Hamilton Airport weeks | `hamilton_airport_start_utc` |
| `wgan_gp` | Synthetic weeks after clipping | None |

Load the archive with `np.load(path, allow_pickle = False)`. The `metadata` entry is a JSON string containing the ordered variables, window length, scenario count per source, seed, training epochs, SHA-256 digest of the weather manifest and simulation settings. The settings preserve the height multiplier, turbine curve parameters, unrounded reference demand and hourly time step.

The original Toronto baseline remains in the weather manifest. The scenario archive contains the four additions. Keep each weekly window separate during scenario analysis. Joining unrelated weeks would create artificial transitions.

### Planned evaluation

Compare the original training baseline with each of the four additions separately. Apply the same battery assumptions, starting-charge rule, capacity candidates, costs and reliability target across methods. Select the least-cost candidate meeting the target and report infeasibility if none qualifies.

Evaluate the selected capacities on continuous Toronto weather for 2023–2024. Freeze the design before the final 2025 evaluation. Report capacity, cost, unmet energy and whether each method met the target. The weekly results above describe one training run and one set of draws. Performance on unseen weather remains an open question.

## Development assistance

Generative AI assisted with interpreting the wind and battery equations, developing and reviewing code, and drafting documentation. The [design decisions](decisions.md) link the technical references and identify the assumptions chosen for this experiment. The numerical results come from the notebooks and their saved outputs.

## Glossary

- **Manifest** identifies the annual weather archives assigned to each data split.
- **Stride** is the interval between successive window starts.
- **Clipping** replaces a value outside a specified range with the nearest allowed value.
- **P10, P90 and P99** are the 10th, 90th and 99th percentiles of the stated quantity.
- **Power (kW)** is a rate. **Energy (kWh)** is power accumulated over time.
