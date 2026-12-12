"""Retrieve and cache hourly Open-Meteo weather data in UTC."""

# Import required libraries
import json
from collections.abc import Sequence
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile
import pandas as pd
import requests

# API endpoint
ARCHIVE_URL = 'https://archive-api.open-meteo.com/v1/archive'


def fetch_hourly_weather(*, site_id: str, latitude: float, longitude: float, start_date: str, end_date: str,
                         variables: list[str], model: str, wind_speed_unit: str) -> tuple[pd.DataFrame, dict[str, str]]:
    '''
    Fetch hourly weather for one site, including both UTC dates.

    Args:
        site_id: Local label attached to each observation.
        latitude: Latitude in decimal degrees.
        longitude: Longitude in decimal degrees.
        start_date: First UTC date, formatted as YYYY-MM-DD.
        end_date: Last UTC date, formatted as YYYY-MM-DD.
        variables: Unique hourly fields in the desired column order.
        model: Open-Meteo model identifier, such as 'era5'.
        wind_speed_unit: API unit code, such as 'ms' for metres per second.

    Returns:
        Hourly records keyed by site_id and UTC time, and the units reported
        for each requested field.

    Raises:
        ValueError: If the site label is blank or the fields are empty or repeated.
        requests.RequestException: If the request fails.
        KeyError: If the API omits a requested field or unit.
    '''
    # Validate site ID and variables are not empty or repeated
    if not site_id.strip():
        raise ValueError('Provide a nonblank site identifier.')
    if not variables or len(variables) != len(set(variables)):
        raise ValueError('Request at least one weather variable and list each only once.')

    parameters = {
        'latitude': latitude,
        'longitude': longitude,
        'start_date': start_date,
        'end_date': end_date,
        'hourly': ','.join(variables),
        'models': model,
        # A fixed offset avoids missing or repeated hours at daylight saving transitions
        'timezone': 'GMT',
        'wind_speed_unit': wind_speed_unit
        }

    # Send request to API endpoint
    response = requests.get(ARCHIVE_URL, params = parameters, timeout = 30)
    response.raise_for_status()
    payload = response.json()

    weather = pd.DataFrame(payload['hourly'])[['time', *variables]]
    weather['time'] = pd.to_datetime(weather['time'], utc = True)
    weather.insert(0, 'site_id', site_id)
    units = {variable: payload['hourly_units'][variable] for variable in variables}

    return weather, units


def weather_year_request(*, year: int, settings: dict[str, object]) -> dict[str, object]:
    '''
    Combine site and weather settings with the inclusive UTC calendar dates.
    '''
    return {
        **settings,
        'start_date': f'{year}-01-01',
        'end_date': f'{year}-12-31',
        'timezone': 'UTC'
        }


def weather_archive_path(*, request: dict[str, object], directory: Path) -> Path:
    '''
    Return the ZIP path for the requested site, dates, and weather settings.
    '''
    # Keep the key stable when callers supply the same settings in a different order
    request_json = json.dumps(request, sort_keys = True)
    request_id = sha256(request_json.encode('utf-8')).hexdigest()[:16]
    site_id = request['site_id']
    start_date = request['start_date']
    end_date = request['end_date']

    return directory / f'{site_id}_{start_date}_{end_date}_{request_id}.zip'


def save_weather_archive(*, weather: pd.DataFrame, units: dict[str, str], request: dict[str, object], directory: Path) -> Path:
    '''
    Save observations and metadata together, replacing the ZIP only after a complete write.
    '''
    directory.mkdir(parents = True, exist_ok = True)
    archive_path = weather_archive_path(request = request, directory = directory)
    metadata = {
        'request': request,
        'units': units,
        'row_count': len(weather)
        }

    # Write beside the destination so an interrupted save leaves the last good ZIP intact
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


def load_weather_archive(*, archive_path: Path, request: dict[str, object]) -> tuple[pd.DataFrame, dict[str, str]]:
    '''
    Load a weather archive and check its metadata.

    Args:
        archive_path: ZIP containing weather.csv and metadata.json.
        request: Expected site, dates, timezone, model, variables, and wind unit.

    Returns:
        Hourly observations with UTC timestamps and the saved measurement units.

    Raises:
        ValueError: If the request differs or the CSV disagrees with the saved row count.
    '''
    with ZipFile(archive_path) as archive:
        metadata = json.loads(archive.read('metadata.json'))
        if metadata['request'] != request:
            raise ValueError(f'{archive_path.name}: archived request settings differ.')

        # A numeric-looking site label such as '001' must retain its leading zeros.
        with archive.open('weather.csv') as weather_file:
            weather = pd.read_csv(weather_file, dtype = {'site_id': str})

    if metadata['row_count'] != len(weather):
        raise ValueError(f'{archive_path.name}: metadata row count differs from the CSV.')

    weather['time'] = pd.to_datetime(weather['time'], utc = True)
    return weather, metadata['units']


def _validate_weather_year(weather: pd.DataFrame, *, site_id: str, year: int, variables: list[str], units: dict[str, str], expected_units: dict[str, str],) -> None:
    '''
    Check a site-year before it enters the archive or a multi-year series.
    '''
    context = f'{site_id}, {year}'
    if weather.columns.tolist() != ['site_id', 'time', *variables]:
        raise ValueError(f'{context}: unexpected weather columns.')
    if not weather['site_id'].eq(site_id).fillna(False).all():
        raise ValueError(f'{context}: unexpected or missing site identifier.')
    if units != expected_units:
        raise ValueError(f'{context}: expected {expected_units}, received {units}.')

    # A duplicate can conceal a missing hour in a row-count check.
    expected_hours = pd.date_range(start = f'{year}-01-01', end = f'{year + 1}-01-01', inclusive = 'left', freq = 'h', tz = 'UTC')
    if not pd.DatetimeIndex(weather['time']).equals(expected_hours):
        raise ValueError(f'{context}: expected a complete, ordered UTC year.')

    missing_count = weather[variables].isna().sum().sum()
    if missing_count:
        raise ValueError(f'{context}: found {missing_count} missing weather measurements.')


def collect_weather_years(*, years: Sequence[int], site_id: str, latitude: float, longitude: float, variables: list[str], model: str,
                          wind_speed_unit: str, expected_units: dict[str, str], directory: Path)-> tuple[pd.DataFrame, pd.DataFrame]:
    '''
    Load complete UTC years for one site and cache validated downloads.

    Args:
        years: Distinct calendar years in ascending order. Gaps between years are allowed.
        site_id: Local site label used in the table and archive filenames.
        latitude: Latitude in decimal degrees.
        longitude: Longitude in decimal degrees.
        variables: Hourly fields in the desired column order.
        model: Open-Meteo model identifier.
        wind_speed_unit: API unit code, such as 'ms'.
        expected_units: Reported units by field, such as 'm/s' for wind speed.
        directory: Folder containing the annual ZIP archives.

    Returns:
        Chronological observations and a log of each year's row count and source.

    Raises:
        ValueError: If years are empty, unordered, or repeated, or a year fails
            the site, schema, unit, or coverage checks.
        requests.RequestException: If a required download fails.
    '''
    if not years or list(years) != sorted(set(years)):
        raise ValueError('Provide at least one year in ascending order without duplicates.')

    settings = {
        'site_id': site_id,
        'latitude': latitude,
        'longitude': longitude,
        'variables': list(variables),
        'model': model,
        'wind_speed_unit': wind_speed_unit
        }
    annual_weather = []
    collection_log = []

    # Collect weather for each year in the sequence and save to archive
    for year in years:
        request = weather_year_request(year = year, settings = settings)
        archive_path = weather_archive_path(request = request, directory = directory)
        from_archive = archive_path.is_file()

        if from_archive:
            weather, units = load_weather_archive(archive_path = archive_path, request = request)
        else:
            weather, units = fetch_hourly_weather(**settings, start_date = request['start_date'], end_date = request['end_date'])

        _validate_weather_year(weather, site_id = site_id, year = year, variables = variables, units = units, expected_units = expected_units)
        if not from_archive:
            save_weather_archive(weather = weather, units = units, request = request, directory = directory)

        annual_weather.append(weather)
        collection_log.append({
            'year': year,
            'hourly_records': len(weather),
            'source': 'archive' if from_archive else 'api'
        })

    return pd.concat(annual_weather, ignore_index = True), pd.DataFrame(collection_log)