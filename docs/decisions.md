# Design decisions

## Keep Toronto as the planning site

The sizing decision concerns one hypothetical microgrid. Hamilton Airport provides a reproducible nearby reference point for the same training hours. Keeping it separate lets us test the value of regional data. Shared weather patterns limit how much independent information it may contribute.

## Use hourly ERA5 in UTC

A common source and model make site comparisons easier to interpret. UTC avoids local daylight-saving gaps and repetitions. Metres per second keep wind speed consistent with the planned turbine model. Wind at 10 m still needs an explicit conversion assumption for a turbine at a different height.

## Test the low-wind definition

The 10th percentile describes the lower tail of Toronto training weather. It is an exploratory choice. The 5th and 20th percentiles show how strongly persistence depends on the cutoff. A turbine power curve and demand profile will determine actual energy shortfalls.

## Fix the reference turbine across comparisons

Use a hypothetical 100 kW turbine at a 30 m hub height. A Canadian wind study lists a commercial Northern Power 100 with this rating and height option. Use a power-law extrapolation with a fixed 0.14 shear exponent, a common onshore assumption in the System Advisor Model. The cubic ramp reflects the relationship between wind speed and available wind power. The curve thresholds and fixed shear represent a simplified model with no Toronto site calibration.

- [Hatch wind study, Northern Power 100 specifications](https://www.gov.nl.ca/em/files/labrador_wind_monitoring.pdf#page=89)
- [System Advisor Model, wind power law](https://sam.nrel.gov/images/web_page_files/sam-help-2021-12-02.pdf#page=329)
- [System Advisor Model, shear coefficient](https://sam.nrel.gov/images/web_page_files/sam-help-2021-12-02.pdf#page=339)
- [U.S. Department of Energy, Small Wind Guidebook](https://www.energy.gov/cmei/systems/windexchange/small-wind-guidebook)

## Set a constant reference load using training data

Set demand at 70% of mean Toronto training generation and hold it fixed across scenario methods. A flat load isolates wind variability. The 70% assumption leaves an aggregate generation margin, while the timing of surplus, battery limits, and conversion losses determine how much load storage can serve. Load sensitivity remains open.

## Preserve stored energy across hours

Use continuous dispatch with an empty initial battery so the simulation starts with no stored energy credit. Track charge and discharge losses with 95% efficiency in each direction, giving 90.25% modeled round-trip efficiency. The 100 kWh capacity and 10 kW power limit illustrate dispatch behavior. The power limit allows the battery to cover the full 5.294 kW reference load when enough stored energy is available.

- [REopt Web Tool User Manual, battery efficiency](https://reopt.nrel.gov/tool/reopt-user-manual.pdf#page=67)

## Use training shortfalls to screen scenario lengths

Compare 24-, 48-, and 72-hour windows using complete generation shortfall runs. The 238-hour maximum and the share of deficit energy in runs longer than 72 hours justify evaluating longer candidates. Consider event coverage and the number of distinct training episodes available at each length before selecting a window. Use a consistent starting-charge rule across scenario methods and carry charge across midnight in continuous historical evaluation.

## Compare generation against accessible alternatives

Longer local history, regional data and block resampling provide progressively different ways to expand the scenario set. Judge synthetic data by how the resulting capacity performs on unseen Toronto weather.
Distributional similarity alone cannot establish planning value.

## Pass named datasets between notebooks

The manifest keeps the experiment independent of Jupyter memory and unrelated downloads. Each annual archive is stored once and referenced by filename. Preserve the manifest and archives together to replay a particular run.