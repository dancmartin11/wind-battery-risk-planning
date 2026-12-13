'''
Simulate hourly battery dispatch for a wind-powered microgrid.
'''

# Import required libraries
import pandas as pd
import numpy as np

def simulate_battery_dispatch(net_power_kw: pd.Series, *, capacity_kwh: float, power_limit_kw: float,
                              charge_efficiency: float, discharge_efficiency: float) -> pd.DataFrame:
    '''
    Dispatch an initially empty battery over consecutive one-hour intervals.

    Args:
        net_power_kw: Finite hourly generation minus demand, in time order.
        capacity_kwh: Usable stored energy in kWh.
        power_limit_kw: Shared charge and discharge limit on the grid side.
        charge_efficiency: Fraction of charging energy added to storage.
        discharge_efficiency: Fraction of withdrawn energy delivered to load.

    Returns:
        Hourly charge, discharge, curtailed power, unmet load, and end-of-hour
        stored energy, aligned to the input index.

    Raises:
        ValueError: If capacity, power, or efficiency settings are invalid.
    '''
    if not (0 <= capacity_kwh < float('inf') and 0 <= power_limit_kw < float('inf')):
        raise ValueError('Battery capacity and power limit must be finite and nonnegative.')

    if not (0 < charge_efficiency <= 1 and 0 < discharge_efficiency <= 1):
        raise ValueError('Battery efficiencies must be greater than zero and at most one.')

    stored_energy_kwh = 0.0
    dispatch_rows = []

    for net_kw in net_power_kw:
        surplus_kw = max(net_kw, 0.0)
        shortfall_kw = max(-net_kw, 0.0)

        # Each interval is one hour, apply efficiencies at the grid-to-storage boundary
        charge_kw = min(surplus_kw, power_limit_kw, (capacity_kwh - stored_energy_kwh) / charge_efficiency)
        discharge_kw = min(shortfall_kw, power_limit_kw, stored_energy_kwh * discharge_efficiency)

        stored_energy_kwh += (charge_kw * charge_efficiency - discharge_kw / discharge_efficiency)
        
        # Keep rounding at a storage limit from producing negative power in the next hour
        stored_energy_kwh = min(capacity_kwh, max(0.0, stored_energy_kwh))

        dispatch_rows.append({
            'charge_kw': charge_kw,
            'discharge_kw': discharge_kw,
            'curtailed_kw': surplus_kw - charge_kw,
            'unmet_load_kw': shortfall_kw - discharge_kw,
            'stored_energy_kwh': stored_energy_kwh,
        })

    return pd.DataFrame(dispatch_rows, index = net_power_kw.index)


def calculate_weekly_unmet_energy(net_power_windows_kw: np.ndarray, *,capacity_kwh: float, battery_settings: dict[str, float], time_step_hours: float) -> np.ndarray:
    '''
    Return unmet energy for each week starting with an empty battery.
    '''
    weekly_unmet_kwh = []

    for net_power_kw in net_power_windows_kw:
        dispatch = simulate_battery_dispatch(pd.Series(net_power_kw), capacity_kwh = capacity_kwh, **battery_settings)
        weekly_unmet_kwh.append(dispatch['unmet_load_kw'].sum() * time_step_hours)

    return np.array(weekly_unmet_kwh)