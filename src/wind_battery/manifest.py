'''
Record and reload the annual archives selected for each experiment split.
'''

# Import required libraries
import json
from hashlib import sha256
from pathlib import Path
import pandas as pd

# Import custom modules from the current package
from .weather import load_weather_archive, weather_archive_path, weather_year_request


# Helper function to calculate the SHA-256 hash of an archive
def _archive_digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def write_weather_manifest(*, manifest_path: Path, splits: dict[str, tuple[dict, pd.DataFrame]], units: dict[str, str]) -> pd.DataFrame:
    '''
    Index the validated annual archives and return a summary by split.

    Args:
        manifest_path: JSON file beside the annual ZIP files.
        splits: Each split name maps to its site settings and collection log.
        units: Measurement units shared by all validated years.

    Returns:
        Site, year range, archive count and hourly record count for each split.
    '''
    archives = {}
    inventory = []

    for split, (settings, log) in splits.items():
        # Derive filenames from the requests so unrelated cached years stay out
        entries = []
        for row in log.itertuples(index = False):
            request = weather_year_request(year = row.year, settings = settings)
            path = weather_archive_path(request = request, directory = manifest_path.parent)
            entries.append({
                'file': path.name,
                'request': request,
                'rows': row.hourly_records,
                'sha256': _archive_digest(path),
            })

        archives[split] = entries
        inventory.append({
            'split': split,
            'site': settings['site_id'],
            'first_year': log['year'].min(),
            'last_year': log['year'].max(),
            'archives': len(entries),
            'site_hours': log['hourly_records'].sum(),
        })

    manifest = {
        'source': 'Open-Meteo Historical Weather API',
        'columns': ['site_id', 'time', *units],
        'units': units,
        'splits': archives
        }
    manifest_path.write_text(json.dumps(manifest, indent = 2) + '\n', encoding = 'utf-8')
    return pd.DataFrame(inventory).set_index('split')


def load_weather_split(*, manifest_path: Path, split: str) -> pd.DataFrame:
    '''
    Load one named split offline in the recorded year order.

    Raises:
        KeyError: If the requested split is absent.
        FileNotFoundError: If the manifest or a required archive is missing.
        ValueError: If an archive has changed or its metadata is inconsistent.
    '''
    manifest = json.loads(manifest_path.read_text(encoding = 'utf-8'))
    # Load each archive in the recorded year order
    frames = []
    for entry in manifest['splits'][split]:
        path = manifest_path.parent / entry['file']
        if _archive_digest(path) != entry['sha256']:
            raise ValueError(f'{path.name} has changed since the manifest was built.')

        weather, units = load_weather_archive(archive_path = path, request = entry['request'])
        if units != manifest['units'] or len(weather) != entry['rows']:
            raise ValueError(f'{path.name} disagrees with the recorded units or row count.')
        frames.append(weather)

    return pd.concat(frames, ignore_index = True)