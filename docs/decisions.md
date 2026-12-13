# Design decisions

This file records why the experiment uses its current data, simulation assumptions and scenario methods. The [methodology](methodology.md) gives the equations, run settings and measured results.

## Weather and simulation

### Keep Toronto as the planning site

The decision concerns one hypothetical Toronto microgrid. Earlier Toronto weather tests the value of a longer local history. Hamilton Airport provides a nearby comparison over the same dates. The sites have a training wind-speed correlation of 0.87, so regional data can repeat some of the same events.

### Use hourly ERA5 in UTC

Request ERA5 for both locations through [Open-Meteo](https://open-meteo.com/en/docs/historical-weather-api). A common product makes site comparisons easier to interpret. The Hamilton Airport label identifies the location of a gridded estimate. UTC avoids missing or repeated local clock hours during daylight-saving changes.

### Check how the definition of low wind affects persistence

Use the Toronto training 10th percentile as an exploratory cutoff. At that threshold, the longest complete spell lasted 24 hours. At the 20th percentile it lasted 44 hours. This sensitivity is why the storage analysis defines a shortfall using turbine output and demand. A wind speed above either percentile can still leave the microgrid short of power.

### Keep the turbine fixed across methods

Use a hypothetical 100 kW turbine with a 30 m hub. The [Northern Power 100 specifications in the Hatch study](https://www.gov.nl.ca/em/files/labrador_wind_monitoring.pdf#page=89) support the choice of rating and hub height. The simplified curve uses project assumptions of 3, 12 and 25 m/s for cut-in, rated speed and cut-out.

The [System Advisor Model power law](https://sam.nrel.gov/images/web_page_files/sam-help-2021-12-02.pdf#page=329) relates the 10 m wind measurement height to the hub height. Its [shear guidance](https://sam.nrel.gov/images/web_page_files/sam-help-2021-12-02.pdf#page=339) describes 0.14 as a common onshore assumption. The cubic ramp draws on the wind-power relationship in the [U.S. Department of Energy Small Wind Guidebook](https://www.energy.gov/cmei/systems/windexchange/small-wind-guidebook). The model has no site-specific calibration for Toronto.

### Set demand once from the training record

Use a flat load equal to 70% of mean Toronto training generation. This gives the turbine an aggregate energy margin while leaving periods when it cannot serve demand. A flat load isolates the effect of wind variability. Recomputing demand for each scenario source would change the task each method faces.

The 70% fraction is an experimental assumption. The load is hypothetical, and the reliability target is a separate planning choice. Sensitivity to the load fraction remains open.

### Carry stored energy across midnight

Start a continuous run empty so it receives no initial energy credit. Preserve charge between hours. In the longest training shortfall the illustrative battery entered the first UTC midnight with just 0.24 kWh remaining. Resetting the battery each day would change what it could deliver.

The illustrative 100 kWh capacity lets us inspect dispatch before selecting a size. A 10 kW power limit can cover the full 5.294 kW load when enough energy is stored. We assume 95% efficiency in each direction, giving 90.25% round-trip efficiency. The [REopt manual](https://reopt.nrel.gov/tool/reopt-user-manual.pdf#page=67) provides context for conversion losses. The symmetric 95% values are a simplification for this experiment.

## Scenario design

### Use a week of weather and start a new window each day

Complete shortfalls longer than 72 hours accounted for 25.30% of the training deficit energy across complete runs. A 168-hour window can represent longer events while retaining 260 non-overlapping weeks. A 336-hour window would leave 130. Starting every 24 hours gives the generator 1,820 weekly windows and lets it see an event at different positions within a week.

Successive windows share six days. A week also cannot contain the full 238-hour training event. Continuous evaluation on unseen weather retains long events and the battery history leading into them.

### Give every additional source the same number of weeks

Use 260 weeks per source because that many whole, non-overlapping weeks fit in the Toronto training record. This sets the volume of added data. The actual historical draws come from the larger pool of daily starts and can repeat or overlap.

Resample whole Toronto weeks with replacement to preserve the order of hours. Reuse the sampled positions for earlier Toronto and Hamilton to match the pattern of repeats. That gives each historical set 238 distinct starts in the reference run. Resampling provides a direct comparison for whether generating new sequences adds value beyond reusing existing ones.

### Inspect rainfall before transforming it

The dry-hour chart shows how often rain is absent. The wet-hour histogram uses a logarithmic count axis to keep infrequent heavy rainfall visible. Among wet hours, the median was 0.40 mm and the 99th percentile was 4.10 mm.

Apply `log1p` to compress the right tail while preserving zero during the log step. Fit feature means and scales on the original Toronto training hours so overlap cannot give some hours extra weight. Check dry-hour frequency and wet-hour intensity separately after decoding. A good fit to one can conceal a poor fit to the other.

## Generative model

### Train a temporal WGAN-GP on complete weeks

The generator creates all four weather variables together. Temporal convolutions let the networks use neighbouring hours, and the critic combines information across the full week. The model samples weeks from random noise without a forecast date or a known weather history. Its ability to preserve long shortfalls must be checked empirically.

ReLU gives the generator a simple hidden activation. The final layer is unrestricted because standardized features can have either sign. The critic uses LeakyReLU with a slope of 0.2 so negative hidden inputs still pass a gradient. These activation choices are design assumptions. Their relative performance has not been tested.

The critic assigns a score to each week. The gradient penalty encourages the input-gradient norm to stay near one along interpolations between real and generated weeks. Omitting batch normalization in the critic keeps each week's score independent of other examples in the batch.

The penalty weight of 10, five critic updates per generator update and Adam settings follow [Gulrajani et al. (2017), Algorithm 1](https://proceedings.neurips.cc/paper_files/paper/2017/file/892c3b1c6dccd52936e27cbd0ff683d6-Paper.pdf#page=4). The 64-dimensional noise vector, convolution widths, batch size of 32 and 50-epoch budget are project choices.

### Treat epoch 50 as a reference run

Use the final epoch of the fixed training budget. The critic score gap narrowed during training, while generator loss rose near the end. A shift in the critic's scoring scale can change generator loss even if the gap stays similar. The curves help diagnose training, but they cannot establish which epoch produces the best weather.

No comparison across checkpoints or random seeds has established an optimum. Model selection remains a separate experiment. This run holds the epoch-50 generator fixed for the sizing and evaluation.

### Record out-of-range values before correcting them

Rainfall is an accumulated amount and wind speed is a magnitude. Both have a lower bound of zero. Use 0–100% as the working range for relative humidity at 2 m. Negative Celsius temperatures are valid. Leave temperature unchanged and avoid upper limits fitted to historical rain or wind maxima. Wind speeds at or above cut-out remain in the weather record and yield zero modeled power.

Clipping moves values outside a bound to the boundary itself. Negative rain and wind become exact zeros, which increases the counts of dry and calm hours. Reporting the original violation rates makes this effect visible. Even after clipping, only 31.89% of generated hours were dry, compared with 88.70% in training. This limits the model's use for rainfall analysis.

### Compare hourly distributions and sustained deficits

Hourly cumulative distributions show whether the generator reproduces values across the range of each weather variable. They lose the order of hours. Weekly exceedance curves show how often long runs and large energy deficits occur.

In the reference sample, the synthetic and resampled Toronto shortfall frequencies differed by 0.80 percentage points. The synthetic 90th percentile of the longest weekly run was 26 hours shorter. The capacity comparison shows how these shorter events can matter downstream. The generated sample led to a smaller battery and that size left more energy unmet than the Toronto-only choice in both continuous periods.

## Reproducibility and evaluation

### Pass named datasets between notebooks

Keep the weather manifest with its annual ZIP archives. Store each additional scenario source separately in one compressed NumPy archive with its units restored. Preserve the historical start times as UTC strings. Synthetic weeks have no observed dates.

The archive records the weather manifest digest, feature order and simulation inputs so the sizing notebook can check its inputs without relying on Jupyter memory. The export saves the generated weeks and omits model weights. Keep the archive to reuse this exact sample because training can vary with the device, software and order of execution.

### Set the weekly reliability target using the Toronto baseline

With no storage, the baseline left 50.08% of demand unmet. With enough capacity to accept every eligible charge under the weekly assumptions, it still left 29.64% unmet. A 35% target captures about three quarters of that available improvement and gives the experiment a common sizing rule. The target is illustrative for this hypothetical microgrid.

Test capacities in 5 kWh steps through 200 kWh to resolve differences near the threshold. Use wider steps through 500 kWh and include the weekly charging bound of 1,596 kWh. Keep the smallest tested size that passes and report when a method has no qualifying size.

### Use the same battery start rule within each comparison

Start each independent planning week empty because the weeks can come from unrelated dates, locations and sources. Carry charge continuously through the 2023-2024 validation run and, after one empty start for the separate test, through all of 2025. In each set, charging and discharge are limited to 10 kW. With enough stored energy, this covers the full load. During surplus, it caps how quickly the battery can recharge.

Use the same 260 non-overlapping Toronto weeks in all planning methods. Add one matched-size scenario set at a time. Each added source therefore supplies half of the weeks in its augmented case. Repeated and overlapping draws can give some events more weight, including in resampled Toronto.

### Save the sizing inputs before using the final year

Notebook 04 saves the planning-selected sizes, validation results, target and simulation settings in `battery_sizing_plan.json`. Notebook 05 keeps those inputs fixed for 2025. The final year is cached separately from the manifest used to build the plan. Notebook 06 checks both input digests so the diagnostics describe the same weeks that produced the sizing choices.

### Compare capacity cost using a common unit cost

Under a common positive cost per usable kWh and a fixed power rating, the smallest qualifying capacity also has the lowest modeled capacity cost. The cost index divides each selected capacity by 90 kWh and multiplies by 100. Installation, power equipment and operating costs are outside the index.

### Pair weather diagnostics with the sizing results

MMD compares the distribution of complete weeks. Temperature and wind autocorrelation measure how each variable carries across hours. Pearson correlation and the Frobenius norm check same-hour relationships across variables. Together with the shortfall charts, these checks explain which weather patterns the generated sample captures poorly.

Fix the Gaussian bandwidth from the Toronto reference to keep MMD scores comparable across sources. Compute autocorrelation separately in each week to avoid creating hourly pairs across unrelated windows. Read the metrics descriptively because the comparison sets can repeat or overlap and resampled Toronto draws from the reference's underlying years.

## Considerations for interpreting the results

- **Weather period.** The 75 kWh and 90 kWh sizes passed in 2025 and missed the target in 2023-2024. The additional unmet energy from 75 kWh was about 698 kWh in 2025. A smaller battery that passes in one year can still provide less reliable service across other weather periods.
- **Scenario horizon.** A 168-hour week cannot contain the full 238-hour training shortfall. Starting each weekly simulation empty also affects which surplus can be stored and used. Continuous evaluation preserves longer events and the charge leading into them.
- **Generator scope.** The experiment evaluates a single WGAN-GP run and 260 generated weeks. In this sample, rainfall was too frequent and sustained shortfalls were shorter than in resampled Toronto. The generator's performance may change with the seed, training budget or window length.
- **Engineering scope.** The fixed load, turbine curve, energy capacity, power limit and efficiencies describe a hypothetical system. The 35% target supports a comparison within that model. A site-specific design would need a service requirement and calibrated local inputs.
