# Design decisions

## Keep Toronto as the planning site

The sizing decision concerns one hypothetical microgrid. Hamilton Airport provides a reproducible nearby reference point for the same training hours. Keeping it separate lets us test the value of regional data. Shared weather patterns limit how much independent information it may contribute.

## Use hourly ERA5 in UTC

A common source and model make site comparisons easier to interpret. UTC avoids local daylight-saving gaps and repetitions. Metres per second keep wind speed consistent with the planned turbine model. Wind at 10 m still needs an explicit conversion assumption for a turbine at a different height.

## Test the low-wind definition

The 10th percentile describes the lower tail of Toronto training weather. It is an exploratory choice. The 5th and 20th percentiles show how strongly persistence depends on the cutoff. A turbine power curve and demand profile will determine actual energy shortfalls.

## Leave scenario duration open

Some low-wind spells span midnight and some exceed a day. Before fixing a window length, measure sustained generation deficits on training data. A 44-hour wind spell alone cannot determine storage capacity.

## Compare generation against accessible alternatives

Longer local history, regional data and block resampling provide progressively different ways to expand the scenario set. Judge synthetic data by how the resulting capacity performs on unseen Toronto weather. Distributional similarity alone cannot establish planning value.

## Pass named datasets between notebooks

The manifest keeps the experiment independent of Jupyter memory and unrelated downloads. Each annual archive is stored once and referenced by filename. Preserve the manifest and archives together to replay a particular run.