'''
Retrieve hourly weather data from Open-Meteo Historical Weather API
'''

# Import required libraries
import pandas as pd
import requests

# Define the base URL for the API
ARCHIVE_URL = 'https://archive-api.open-meteo.com/v1/archive'

# Define function to retrieve weather data
def fetch_hourly_weather(
    *,
    site_id: str,
    latitude: float,
    longitude: float,
    start_date: str,
    end_date: str,
    variables: list[str],
    model: str,
    wind_speed_unit : str,
) -> tuple[pd.DataFrame, dict[str, str]]:
    '''
    Fetch hourly weather data for one site between two dates from Open-Meteo archive API.
    
    Args:
        site_id: Site identifier to attach each hourly record.
        latitude: Latitude of the site in decimal degrees.
        longitude: Longitude of the site in decimal degrees.
        start_date: First UTC date to retrieve in YYYY-MM-DD format.
        end_date: Last UTC date to retrieve (inclusive) in YYYY-MM-DD format.
        variables: Hourly Open-Meteo variables to retrieve in the desired column order.
        model: Open-Meteo weather model identifier, like 'era5' or 'nam4km'.
        wind_speed_unit: Open-Meteo wind speed unit code, such as 'ms' or 'm/s'.
        
    Returns:
        A pair containing the hourly DataFrame and a mapping from variable names to units reported by the API.
        The first two columns are 'site_id' and 'time'. Timestamps are timezone-aware and use the UTC timezone.
        
    Raises:
        ValueError: If site_id is blank or variables is empty or has duplicates.
        requests.RequestException: If the API request fails, times out, or returns an error status code.
        KeyError: If the response omits a requested variable or its unit.
    '''
    
    if not site_id.strip():
        raise ValueError('site_id is required and must contain a non-blank character.')
    if not variables:
        raise ValueError('Request at least one hourly weather variable.')
    if len(variables) != len(set(variables)):
        raise ValueError('Variables must be unique, please check the list for duplicates.')
    
    # Construct the API request parameters
    params = {
        'latitude': latitude,
        'longitude': longitude,
        'start_date': start_date,
        'end_date': end_date,
        'hourly': ','.join(variables),
        'models': model,
        'timezone': 'GMT',
        'wind_speed_unit': wind_speed_unit,
    }
    
    # Send the API request
    response = requests.get(ARCHIVE_URL, params = params, timeout = 30)
    response.raise_for_status()
    payload = response.json()
    
    # Extract the weather data
    weather = pd.DataFrame(payload['hourly'])[['time', *variables]]
    weather['time'] = pd.to_datetime(weather['time'], utc = True)
    weather.insert(0, 'site_id', site_id)
    
    # Extract the variable units
    units = {name: payload['hourly_units'][name] for name in variables}
    
    return weather, units