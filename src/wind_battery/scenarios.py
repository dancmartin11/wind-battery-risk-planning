'''
Extract contiguous weather sequences for scenario training and sampling.
'''

# Import required libraries
import numpy as np
import pandas as pd
from numpy.typing import NDArray


def extract_weather_windows(weather: pd.DataFrame, *, variables: list[str], window_hours: int, stride_hours: int) -> tuple[NDArray[np.float32], pd.DatetimeIndex]:
    '''
    Extract fixed-length windows from one validated hourly weather series.

    Args:
        weather: Complete, ordered UTC observations for one site and split.
        variables: Weather columns in the desired feature order.
        window_hours: Number of consecutive hours in each window.
        stride_hours: Hours between successive window starts.

    Returns:
        Weather values shaped (windows, hours, variables) and the UTC
        start timestamp of each window.

    Raises:
        ValueError: If the window cannot fit or the stride is non-positive.
    '''
    if not 1 <= window_hours <= len(weather):
        raise ValueError('Window length must fit within the weather series.')
    if stride_hours < 1:
        raise ValueError('Window stride must be at least one hour.')

    start_rows = list(range(0, len(weather) - window_hours + 1, stride_hours))
    weather_values = weather[variables].to_numpy(dtype = np.float32)

    windows = np.stack([weather_values[start:start + window_hours] for start in start_rows])
    start_times = pd.DatetimeIndex(weather['time'].iloc[start_rows])

    return windows, start_times