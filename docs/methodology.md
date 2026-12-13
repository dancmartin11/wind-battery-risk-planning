# Weather data and evaluation

The experiment follows one hypothetical microgrid in Toronto. It measures three quantities at different stages of the analysis.

| Quantity | When it is measured | Meaning |
| --- | --- | --- |
| Low-wind spell | Before the turbine model | Consecutive hours at or below a wind-speed threshold. |
| Generation shortfall | Before battery dispatch | Wind generation falls below the reference load. The energy deficit sums the missing energy over those hours. |
| Unmet demand | After battery dispatch | Energy that wind generation and the battery together cannot supply. |

The weekly scenario comparisons measure generation shortfalls. The sizing and continuous evaluation measure unmet demand after battery dispatch.

## 1. Weather records

[Notebook 01](../notebooks/01_weather_data.ipynb) retrieves hourly ERA5 reanalysis through the [Open-Meteo Historical Weather API](https://open-meteo.com/en/docs/historical-weather-api). The Toronto and Hamilton Airport coordinates identify points in a gridded weather product. Both series use UTC.

| Manifest split | Site | Years | Site-hours | Use |
| --- | --- | --- | ---: | --- |
| `training` | Toronto | 2018–2022 | 43,824 | Fit preprocessing and the generator, define demand and resample weeks |
| `earlier_history` | Toronto | 2013–2017 | 43,824 | Compare a longer local history |
| `regional` | Hamilton Airport | 2018–2022 | 43,824 | Compare nearby weather on matching dates |
| `validation` | Toronto | 2023–2024 | 17,544 | Validate the selected sizes |

One site-hour is one hour at one location. A one-day sample from 2024 checks the API schema and units. The training statistics and model fit use Toronto 2018–2022 only. Notebook 05 retrieves Toronto 2025 separately for the final evaluation. The 8,760 test hours are cached in `data/raw/weather/holdout/` and stay outside the original manifest.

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

## 7. Battery sizing on planning weeks

[Notebook 04](../notebooks/04_battery_sizing.ipynb) builds the baseline from 260 complete, non-overlapping Toronto training weeks. The last 144 hours of the training record form a partial week and stay outside the sweep. Each augmented method adds 260 weeks from one source. Within each set the weeks have equal weight.

Start the battery empty in each planning week and carry charge forward through its 168 hours. Apply the same 5.294 kW reference load, 10 kW grid-side charge and discharge limit, and 95% efficiency in each direction. The weekly comparison uses total unmet energy divided by total demand. Each week has the same duration and load, so the mean of the weekly shares gives the same result.

### Feasibility and capacity selection

With zero storage, the baseline left 50.08% of demand unmet. A capacity of 1,596 kWh can accept an entire week of charging at the power limit after charge losses. That is the weekly charging bound, calculated as 168 h × 10 kW × 0.95. Even at that bound, the baseline left 29.64% unmet because the timing of surplus, the empty start and conversion losses still apply.

Set an illustrative target of at most 35% of total demand unmet. Sweep 0-200 kWh in 5 kWh steps, 225-500 kWh in 25 kWh steps, and 1,596 kWh as the charging bound. Select the smallest tested capacity that reaches the target. Compute the P90 of weekly unmet energy to describe the more severe weeks for each selected case.

| Planning method | Selected usable capacity | Planning demand unmet | P90 weekly unmet energy | Demand unmet at charging bound |
| --- | ---: | ---: | ---: | ---: |
| Toronto only | 90 kWh | 34.72% | 570.88 kWh | 29.64% |
| Toronto + resampled Toronto | 105 kWh | 34.93% | 584.41 kWh | 30.81% |
| Toronto + earlier Toronto | 90 kWh | 34.84% | 576.97 kWh | 29.55% |
| Toronto + Hamilton Airport | No qualifying size | N/A | N/A | 35.08% |
| Toronto + WGAN-GP | 75 kWh | 34.80% | 542.84 kWh | 27.90% |

Hamilton missed the target by 0.08 percentage points even at the weekly charging bound. Under the same starting state, charge limit and efficiencies, raising energy capacity beyond that bound cannot recover the remaining deficit.

## 8. Continuous evaluation on unseen weather

Notebook 04 evaluates each selected size over the full 17,544 hours of Toronto weather from 2023-2024. The battery starts empty at the beginning of 2023 and carries its charge into 2024. Section 6 then writes `data/processed/battery_sizing_plan.json` with the capacities selected on planning weeks, the validation results, the 35% target, simulation inputs and the manifest and scenario archive digests.

[Notebook 05](../notebooks/05_final_evaluation.ipynb) uses the saved plan to evaluate the same sizes on the 8,760 hours of 2025. Each battery starts empty at the beginning of this separate run. Charge carries forward hour by hour through the year. The Toronto-only and earlier Toronto methods selected the same size and share one dispatch result in each period. Hamilton has no selected capacity to evaluate.

| Usable capacity | 2023-2024 unmet demand | 2025 unmet demand | 2025 unmet energy | 2025 hours with unmet load | Capacity cost index |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 75 kWh | 40.43% | 31.59% | 14,650.94 kWh | 3,342 | 83.33 |
| 90 kWh | 38.96% | 30.09% | 13,952.82 kWh | 3,168 | 100.00 |
| 105 kWh | 37.68% | 28.83% | 13,367.98 kWh | 3,027 | 116.67 |

Every selected size missed the target in validation and met it in the 2025 test. Relative to Toronto alone, WGAN-GP selected 16.7% less usable capacity and left 698.12 kWh more demand unmet in 2025. The capacity cost index sets the 90 kWh Toronto-only choice to 100 and assumes the same cost per usable kWh at the fixed power rating. The index covers the cost of energy capacity only.

## 9. Additional checks on the scenario archive

[Notebook 06](../notebooks/06_scenario_diagnostics.ipynb) verifies the scenario archive and weather manifest digests against the saved plan. It compares each 260-week addition with the same 260 Toronto training weeks used in Notebook 04. The diagnostics describe this sample and use the archives saved before the final evaluation.

### Distribution of complete weeks

Apply the Notebook 03 rainfall transform and per-feature standardization fitted on the full Toronto training record. Flatten each week into one vector of 672 values, preserving the order of hours and features. Use a Gaussian radial basis function kernel with a bandwidth equal to the median Euclidean distance between distinct Toronto reference week vectors. Hold that bandwidth fixed across sources.

Use the biased empirical maximum mean discrepancy (MMD) of Gretton et al. (2012). Its square is the mean kernel similarity within the reference sample plus the mean similarity within the comparison sample minus twice the mean cross-sample similarity. Each within-sample mean includes self-pairs. Take the square root to report MMD. The bandwidth rule adapts the median distance heuristic to one fixed reference distribution.

- [Gretton et al. (2012), A Kernel Two-Sample Test](https://jmlr.org/papers/v13/gretton12a.html)
- [Garreau et al., Large Sample Analysis of the Median Heuristic](https://arxiv.org/abs/1707.07269)

### Autocorrelation and cross-variable correlation

For temperature and wind speed, subtract the mean of each week and calculate the sample autocorrelation for lags 1-24 hours. The denominator is the sum of squared deviations over the full week. Omit constant weeks from the autocorrelation calculation. Average the curves across weeks for each source, then take the mean absolute error over the 24 lags relative to Toronto. [NIST autocorrelation definition](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35c.htm)

For each source, build a Pearson correlation matrix from the four variables matched by hour, using their original units. Subtract the Toronto matrix. The Frobenius norm is the square root of the sum of squared differences across all 16 matrix entries.

| Added source | Gaussian MMD | Temperature ACF MAE | Wind ACF MAE | Correlation Frobenius error |
| --- | ---: | ---: | ---: | ---: |
| Resampled Toronto | 0.0449 | 0.0257 | 0.0132 | 0.0477 |
| Earlier Toronto | 0.0592 | 0.0221 | 0.0184 | 0.1527 |
| Hamilton Airport | 0.0697 | 0.0278 | 0.0248 | 0.1189 |
| WGAN-GP | 0.1176 | 0.1770 | 0.0855 | 0.1998 |

WGAN-GP had the largest discrepancy in all four columns. Toronto's average temperature autocorrelation at a 24-hour lag was 0.38, compared with -0.03 for WGAN-GP. Wind autocorrelation was 0.94 and 0.93 at one hour, respectively, then 0.18 and 0.05 at 12 hours. The heatmap's largest absolute cross-variable change was about +0.10 in the humidity-rain correlation.

Read the metrics within each column. They summarize different properties and use different scales. Historical draws can repeat or overlap, and the resampled Toronto sample comes from the same record as the reference. The table ranks these samples descriptively. It contains no significance tests or pass thresholds.

## Development assistance

Generative AI assisted with interpreting the wind and battery equations, developing and reviewing code, and drafting documentation. The [design decisions](decisions.md) link the technical references and identify the assumptions chosen for this experiment. The numerical results come from the notebooks and their saved outputs.

## Glossary

| Term | Meaning in this project |
| --- | --- |
| ACF (autocorrelation function) | Correlation of a variable with itself at successive lags. The 24-hour temperature ACF checks how strongly temperatures tend to recur one day apart within a week. |
| Battery capacity (kWh) | Usable energy the battery can store. The capacity sweep compares sizes while holding the battery power limit fixed. |
| Capacity cost index | Relative cost of usable energy capacity at an assumed common cost per kWh. The 90 kWh Toronto-only choice is 100. |
| Clipping | Replaces values outside specified bounds with the nearest boundary. In the generated weather it can create additional exact-zero rain and wind values. |
| Critic | The network that scores observed and generated weeks during WGAN-GP training. Its score guides generator updates. |
| Curtailment | Wind generation left unused after serving demand and charging the battery within its limits. |
| ERA5 reanalysis | A gridded estimate of past weather that combines a model with historical observations. The project requests the same product for all sites and periods. |
| Frobenius norm | Square root of the sum of squared entries of a matrix. Here those entries are differences between two weather correlation matrices. |
| Generation shortfall | The gap when wind generation is below load, measured before battery dispatch. Consecutive shortfall hours form a run. |
| Holdout | The separate 2025 Toronto record used once the sizing choices and settings were fixed. |
| Kernel bandwidth | The distance scale that controls how quickly Gaussian similarity falls as two weeks differ. It is fixed from Toronto for the MMD comparisons. |
| Lag | Time between the observations being compared. A lag of 12 means observations 12 hours apart. |
| MAE (mean absolute error) | Average size of a difference regardless of sign. For ACF, average the absolute difference from the Toronto curve over lags 1-24. |
| Manifest and SHA-256 digest | The manifest lists the annual ZIP archives in each weather split. A SHA-256 digest is a fingerprint of the exact file bytes. |
| MMD (maximum mean discrepancy) | A kernel-based difference between two distributions. Here it summarizes how closely one set of complete weather weeks matches the Toronto reference. |
| P10, P90 and P99 | The 10th, 90th and 99th percentiles. P90 weekly unmet energy summarizes the upper end of unmet energy across weeks. |
| Pearson correlation | A measure of the direction and strength of a linear relationship between two variables. For the correlation matrix, each pair uses values from the same hour. |
| Power (kW) and energy (kWh) | Power is the rate at which energy is supplied, stored or used. One kW sustained for one hour delivers one kWh. |
| RBF kernel (radial basis function) | A similarity function based on distance between inputs. The Gaussian RBF used here assigns higher similarity to pairs of weeks that are closer after scaling. |
| Reliability target | The maximum permitted share of total demand left unmet. This experiment uses an illustrative target of 35%. |
| State of charge | Energy stored in the battery at a given point in the dispatch simulation, tracked here in kWh. |
| Stride | Time between successive window starts. A 24-hour stride makes consecutive 168-hour windows overlap by six days. |
| Unmet demand | Energy that remains unsupplied after wind generation and battery discharge. The unmet share divides this energy by total demand. |
| Validation | The 2023-2024 continuous Toronto record that checks the sizes chosen from the planning weeks before the 2025 final test. |
| WGAN-GP | Wasserstein generative adversarial network with gradient penalty. It generates complete weather weeks from random noise and compares them with training weeks through a critic. |
| Weekly charging bound | Capacity large enough to accept every hour of charging at the power limit during an empty-start week. It gives a lower bound on unmet demand under the fixed weekly dispatch settings. |
