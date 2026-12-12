'''
Identify low-wind spells in hourly weather series.
'''

# Import required libraries
import pandas as pd


def find_complete_low_wind_spells(wind_speed: pd.Series, *, threshold: float) -> pd.DataFrame:
    '''
    Find complete runs of hours at or below the wind-speed cutoff.

    Args:
        wind_speed: Consecutive hourly readings with a timezone-aware index.
        threshold: Inclusive cutoff in the same units as the readings.

    Returns:
        One row per fully observed spell with inclusive start and end times,
        duration in hours, and a flag for crossing UTC midnight.

    Raises:
        ValueError: If readings are missing, the series is empty, or timestamps
            lack a timezone or fail to form a continuous hourly sequence.
    '''
    
    # Validate wind speed series is timezone-aware and not empty
    timestamps = wind_speed.index
    if not isinstance(timestamps, pd.DatetimeIndex) or timestamps.tz is None:
        raise ValueError('Wind speed requires a timezone-aware DatetimeIndex.')
    if wind_speed.empty or wind_speed.isna().any():
        raise ValueError('Provide a nonempty wind series without missing readings.')

    # Each observation counts as one hour when measuring duration
    expected_hours = pd.date_range(timestamps[0], periods = len(timestamps), freq = 'h')
    if not timestamps.equals(expected_hours):
        raise ValueError('Wind speed must contain consecutive hours in order.')

    is_low = wind_speed.le(threshold)
    spell_starts = is_low & ~is_low.shift(fill_value = False)
    spell_ids = spell_starts.cumsum()
    low_hours = timestamps.to_series()[is_low]
    spells = (low_hours.groupby(spell_ids[is_low], sort = False).agg(start = 'first', end = 'last', duration_hours = 'size'))

    # Both transitions must be visible to know a spell's full duration
    fully_observed = spells['start'].gt(timestamps[0]) & spells['end'].lt(timestamps[-1])
    complete = spells.loc[fully_observed].reset_index(drop = True)
    start_dates = complete['start'].dt.tz_convert('UTC').dt.normalize()
    end_dates = complete['end'].dt.tz_convert('UTC').dt.normalize()
    complete['crosses_utc_midnight'] = start_dates.ne(end_dates)

    return complete


def estimate_turbine_power(hub_wind_mps: pd.Series, *, rated_power_kw: float, cut_in_mps: float, rated_speed_mps: float, cut_out_mps: float) -> pd.Series:
    '''
    Estimate turbine power from hourly hub-height wind speeds.

    Args:
        hub_wind_mps: Wind speeds in metres per second at the turbine hub.
        rated_power_kw: Maximum modeled power in kilowatts.
        cut_in_mps: Wind speed at which the power curve starts rising.
        rated_speed_mps: Wind speed at which the turbine reaches rated power.
        cut_out_mps: Wind speed at which the turbine shuts down.

    Returns:
        Estimated power in kilowatts, indexed like the input series.

    Raises:
        ValueError: If rated power is nonpositive or speed thresholds are invalid.
    '''
    if not (rated_power_kw > 0 and 0 <= cut_in_mps < rated_speed_mps < cut_out_mps):
        raise ValueError('Set positive rated power and increasing speed thresholds.')

    operating_wind_mps = hub_wind_mps.clip(lower = cut_in_mps, upper = rated_speed_mps)

    # Scale the cubic ramp so it reaches rated power exactly at rated wind speed
    power_fraction = ((operating_wind_mps ** 3 - cut_in_mps ** 3) / (rated_speed_mps ** 3 - cut_in_mps ** 3))
    power_kw = rated_power_kw * power_fraction
    
    return power_kw.mask(hub_wind_mps.ge(cut_out_mps), 0.0).rename('wind_power_kw')