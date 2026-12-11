'''
Retrieve hourly weather data from Open-Meteo Historical Weather API
'''

# Import required libraries
import pandas as pd
import requests
import json
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZipFile, ZIP_DEFLATED
from collections.abc import Sequence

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

# Define function to save weather data to a zip archive
def save_weather_archive(
    *,
    weather: pd.DataFrame,
    units: dict[str, str],
    request : dict[str, object],
    directory : Path,
) -> Path:
    '''
    Save hourly weather and its request metadata in a single archive
    
    Args:
        weather: DataFrame containing hourly weather data with 'site_id' and 'time' columns.
        units: Measurement units returned from the requested variables.
        request: Dictionary containing the API request parameters (settings used to generate the weather data).
        directory : Local directory to save the archive.
        
    Returns:
        Path to the saved ZIP archive.
    '''
    
    directory.mkdir(parents = True, exist_ok = True)

    # Build the archive path for the request
    archive_path = weather_archive_path(request = request, directory = directory)
    
    # Record the metadata
    metadata = {
        'request': request,
        'units': units,
        'row_count': len(weather),
    }
    
    # Finish writing both files before replacing existing archive (closing temp file first also allows zipfile to open it on Windows)
    with NamedTemporaryFile(dir = directory, delete = False) as temporary_file:
        temporary_path = Path(temporary_file.name)

    try:
        with ZipFile(temporary_path, mode = 'w', compression = ZIP_DEFLATED) as archive:
            archive.writestr('weather.csv', weather.to_csv(index = False))
            archive.writestr('metadata.json', json.dumps(metadata, indent = 2))

        temporary_path.replace(archive_path)
    finally:
        temporary_path.unlink(missing_ok = True)

    return archive_path

# Define function to build the archive path for a set of weather request settings
def weather_archive_path(
    *,
    request: dict[str, object],
    directory: Path,
) -> Path:
    '''
    Build the archive path for a set of weather request settings.

    Args:
        request: Settings used to retrieve the weather observations.
        directory: Local directory for weather archives.

    Returns:
        The path corresponding to the request.
    '''
    
    # Preserve the filename scheme used by the existing archives.
    request_json = json.dumps(request, sort_keys = True)
    request_id = sha256(request_json.encode('utf-8')).hexdigest()[:16]
    site_id = request['site_id']
    start_date = request['start_date']
    end_date = request['end_date']

    return directory / f'{site_id}_{start_date}_{end_date}_{request_id}.zip'

# Define function to load weather data from a zip archive
def load_weather_archive(
    *,
    archive_path: Path,
    request: dict[str, object],
) -> tuple[pd.DataFrame, dict[str, str]]:
    '''
    Read archived hourly observations and their units.

    Args:
        archive_path: Path to the ZIP archive.
        request: Expected settings for the archived request.

    Returns:
        The weather DataFrame with UTC timestamps and its measurement units.

    Raises:
        ValueError: If the archived request or row count differs.
    '''
    
    # Read the metadata and weather data from the archive
    with ZipFile(archive_path, mode = 'r') as archive:
        with archive.open('metadata.json') as metadata_file:
            metadata = json.load(metadata_file)

        # Read site identifiers as text, including identifiers made of digits.
        with archive.open('weather.csv') as weather_file:
            weather = pd.read_csv(weather_file, dtype = {'site_id': str})

    if metadata.get('request') != request:
        raise ValueError(f'{archive_path.name}: archived request settings differ.')

    if metadata.get('row_count') != len(weather):
        raise ValueError(
            f'{archive_path.name}: metadata row count differs from the CSV.'
        )

    # CSV stores timestamps as text, so restore timezone-aware UTC values.
    weather['time'] = pd.to_datetime(weather['time'], utc = True)

    return weather, metadata['units']

# Define function to collect complete calendar years of hourly weather for one site
def collect_weather_years(
    *,
    years: Sequence[int],
    site_id: str,
    latitude: float,
    longitude: float,
    variables: list[str],
    model: str,
    wind_speed_unit: str,
    expected_units: dict[str, str],
    directory: Path,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    '''
    Collect complete calendar years of hourly weather for one site.

    Args:
        years: Calendar years in ascending order, with no duplicates.
        site_id: Identifier attached to each hourly observation.
        latitude: Site latitude in decimal degrees.
        longitude: Site longitude in decimal degrees.
        variables: Hourly variables to retrieve in the desired column order.
        model: Open-Meteo weather model identifier.
        wind_speed_unit: Open-Meteo wind speed unit code.
        expected_units: Expected measurement units for the requested variables.
        directory: Local directory for weather archives.

    Returns:
        The combined hourly observations and a collection log by year.

    Raises:
        ValueError: If the year sequence or the weather data fails validation.
    '''
    
    # Check that the year sequence is valid
    if not years or list(years) != sorted(set(years)):
        raise ValueError(
            'Provide at least one year, in ascending order without duplicates.'
        )

    # Initialize the frames and collection log
    expected_columns = ['site_id', 'time', *variables]
    frames = []
    collection_log = []

    # Collect the weather data for each year
    for year in years:
        # Use the same settings for retrieval and archive identification.
        fetch_parameters = {
            'site_id': site_id,
            'latitude': latitude,
            'longitude': longitude,
            'start_date': f'{year}-01-01',
            'end_date': f'{year}-12-31',
            'variables': list(variables),
            'model': model,
            'wind_speed_unit': wind_speed_unit,
        }
        request = {**fetch_parameters, 'timezone': 'UTC'}
        archive_path = weather_archive_path(request = request, directory = directory)

        from_archive = archive_path.is_file()
        if from_archive:
            frame, units = load_weather_archive(archive_path = archive_path, request = request)
        else:
            frame, units = fetch_hourly_weather(**fetch_parameters)

        # Apply the same checks to cached and downloaded records.
        context = f'{site_id}, {year}'
        if frame.columns.tolist() != expected_columns:
            raise ValueError(f'{context}: unexpected weather columns.')

        if not frame['site_id'].eq(site_id).fillna(False).all():
            raise ValueError(f'{context}: unexpected or missing site identifier.')

        # Compare every expected UTC hour to detect gaps, duplicates, and disorder.
        expected_hours = pd.date_range(
            start = fetch_parameters['start_date'],
            end = f'{year + 1}-01-01',
            freq = 'h',
            inclusive = 'left',
            tz = 'UTC',
        )
        if not pd.DatetimeIndex(frame['time']).equals(expected_hours):
            raise ValueError(f'{context}: expected a complete, ordered UTC year.')

        if units != expected_units:
            raise ValueError(f'{context}: measurement units differ from those expected.')

        missing_count = frame[variables].isna().sum().sum()
        if missing_count:
            raise ValueError(f'{context}: found {missing_count} missing weather measurements.')

        # Write new archives only after the records pass validation.
        if not from_archive:
            save_weather_archive(
                weather = frame,
                units = units,
                request = request,
                directory = directory,
            )

        frames.append(frame)
        collection_log.append({
            'year': year,
            'hourly_records': len(frame),
            'source': 'archive' if from_archive else 'api',
        })

    # Each year's records are already ordered, and years were visited in order.
    observations = pd.concat(frames, ignore_index = True)
    return observations, pd.DataFrame(collection_log)