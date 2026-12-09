# -*- coding: utf-8 -*-
"""
Weather data for OptiBase: hourly PV generation and wind speed from renewables.ninja.

Data are requested once per location and stored as CSV files in the weather
cache directory. Later runs for the same location use the cached files, so
OptiBase also works without internet access once the data have been downloaded.

Data source: renewables.ninja (Stefan Pfenninger and Iain Staffell). Please check
the licence terms on https://www.renewables.ninja before using the data.

Copyright (C) 2025-2026 Leon Himmelsbach
Licensed under the GNU General Public License, version 3 or (at your option) any later
version (GPL-3.0-or-later, see LICENSE).
"""
import hashlib
import json
import math
import os
import re
from io import StringIO

import numpy as np
import pandas as pd
import requests

from . import config


class WeatherDataError(Exception):
    """Raised when weather data cannot be obtained or fail the plausibility checks."""


def get_api_token():
    """Return the renewables.ninja API token (environment variable first, then config)."""
    token = os.environ.get('RENEWABLES_NINJA_TOKEN', '').strip() or str(config.renewables_ninja_token).strip()
    if not token:
        raise WeatherDataError(
            'No renewables.ninja API token found.\n'
            'Set the environment variable RENEWABLES_NINJA_TOKEN or enter the token in '
            'optibase/config.py (renewables_ninja_token). See README, section "API token".')
    return token


PROGRAM_FOLDER = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def cache_directory():
    """Weather cache folder; a relative path in config refers to the OptiBase program folder."""
    return os.path.join(PROGRAM_FOLDER, os.path.expanduser(config.weather_cache_directory))


def _cache_path(kind, latitude, longitude):
    """File name of the cached data set for one location and the current settings."""
    if kind == 'pv':
        detail = (f'{config.pv_dataset}_tilt{config.tilt_pv_generator}_azim{config.azimuth_pv_generator}'
                  f'_loss{config.system_loss_pv_generator}')
    else:
        detail = f'h{config.reference_height_wind_data}'
    name = f'{kind}_{latitude:.4f}_{longitude:.4f}_{config.weather_year}_{detail}.csv'
    name = re.sub(r'[^A-Za-z0-9_.+-]', '_', name)   # only characters that are safe in file names
    return os.path.join(cache_directory(), name)


def cache_files(latitude, longitude):
    """Paths of the cached PV and wind files of one location."""
    return _cache_path('pv', latitude, longitude), _cache_path('wind', latitude, longitude)


def sha256(path):
    """SHA-256 checksum of a file (to document the weather data used)."""
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def _request(session, url, params, label):
    """Send one request to renewables.ninja and return the 'data' part as DataFrame."""
    try:
        response = session.get(url, params=params, timeout=config.api_timeout)
    except requests.exceptions.ConnectionError as error:
        raise WeatherDataError(
            f'No connection to renewables.ninja while requesting the {label} data.\n'
            'Check the internet connection. Locations that were calculated before are '
            'available offline from the weather cache.') from error
    except requests.exceptions.Timeout as error:
        raise WeatherDataError(
            f'renewables.ninja did not answer within {config.api_timeout} s ({label} data). '
            'Please try again later.') from error
    except requests.exceptions.RequestException as error:
        raise WeatherDataError(f'Error while requesting the {label} data: {error}') from error

    if response.status_code in (401, 403):
        raise WeatherDataError(
            'renewables.ninja rejected the API token (HTTP {}). Check the token in your '
            'renewables.ninja profile and in RENEWABLES_NINJA_TOKEN.'.format(response.status_code))
    if response.status_code == 429:
        raise WeatherDataError(
            'The request limit of renewables.ninja has been reached (HTTP 429). '
            'Please wait and try again later.')
    if response.status_code != 200:
        raise WeatherDataError(
            f'renewables.ninja returned HTTP {response.status_code} for the {label} data:\n'
            f'{response.text[:300]}')

    try:
        parsed = json.loads(response.text)
    except ValueError as error:
        raise WeatherDataError(f'The {label} response of renewables.ninja is not valid JSON.') from error
    if not isinstance(parsed, dict) or 'data' not in parsed:
        raise WeatherDataError(f'The {label} response of renewables.ninja contains no "data" field.')
    data = pd.read_json(StringIO(json.dumps(parsed['data'])), orient='index')
    data.index = pd.to_datetime(data.index)
    return data


def check_weather_data(data, column, label, upper_limit):
    """Plausibility checks of a downloaded or cached data set (complete year, numbers, range, no gaps)."""
    if data.empty:
        raise WeatherDataError(f'The {label} data set is empty.')
    if column not in data.columns:
        raise WeatherDataError(f'Column "{column}" is missing in the {label} data.')
    if not pd.api.types.is_numeric_dtype(data[column]):
        raise WeatherDataError(f'The {label} data contain values that are not numbers.')
    expected = pd.date_range(f'{config.weather_year}-01-01 00:00', f'{config.weather_year}-12-31 23:00', freq='h')
    if len(data) != len(expected):
        missing = sorted(set(expected) - set(data.index))[:5]
        raise WeatherDataError(
            f'{label} data incomplete: expected {len(expected)} hourly values, received {len(data)}. '
            f'First missing time stamps: {missing}')
    if not pd.DatetimeIndex(data.index).equals(expected):
        raise WeatherDataError(f'The time stamps of the {label} data do not match the hours of '
                               f'{config.weather_year}.')
    if data[column].isna().any():
        raise WeatherDataError(f'{int(data[column].isna().sum())} missing values in the {label} data.')
    if data[column].min() < 0 or data[column].max() > upper_limit:
        raise WeatherDataError(
            f'Implausible {label} values: min = {data[column].min():.3f}, max = {data[column].max():.3f}.')


def _write_cache(data, path):
    """Write a data set to the cache in one step (no half-written files after an interruption)."""
    tmp = path + '.tmp'
    data.to_csv(tmp, index_label='time')
    os.replace(tmp, path)


def _read_cache(path, column, label, upper_limit):
    """Read and check a cached data set; a damaged file gives a message with the remedy."""
    try:
        data = pd.read_csv(path, index_col='time', parse_dates=True)
        check_weather_data(data, column, label, upper_limit)
    except (WeatherDataError, ValueError, KeyError, OSError, pd.errors.ParserError) as error:
        raise WeatherDataError(
            f'The cached {label} data cannot be used: {error}\n'
            f'Delete the file {path}; it will be downloaded again at the next calculation.') from error
    return data[column]


def get_weather_data(latitude, longitude, utc_offset=None):
    """
    Return hourly PV output per kWp and wind speed at the reference height for one location,
    shifted to the local time (see utc_offset_hours).

    utc_offset : UTC offset of the local time in hours (None = config.utc_offset_hours)

    Returns
    -------
    pv : pandas.Series   PV output in kW per kWp installed (0...1), one value per hour of the year
    wind_speed : pandas.Series   wind speed in m/s at config.reference_height_wind_data
    """
    os.makedirs(cache_directory(), exist_ok=True)
    path_pv, path_wind = cache_files(latitude, longitude)

    if not (os.path.exists(path_pv) and os.path.exists(path_wind)):
        token = get_api_token()
        session = requests.session()
        session.headers = {'Authorization': 'Token ' + token}
        year = config.weather_year
        if not os.path.exists(path_pv):
            print('Requesting PV data from renewables.ninja ...')
            pv_data = _request(session, config.renewables_ninja_api + 'data/pv', {
                'lat': latitude, 'lon': longitude,
                'date_from': f'{year}-01-01', 'date_to': f'{year}-12-31',
                'dataset': config.pv_dataset, 'capacity': 1.0,
                'system_loss': config.system_loss_pv_generator, 'tracking': 0,
                'tilt': config.tilt_pv_generator, 'azim': config.azimuth_pv_generator,
                'format': 'json'}, 'PV')
            check_weather_data(pv_data, 'electricity', 'PV', 1.2)
            _write_cache(pv_data[['electricity']], path_pv)
        if not os.path.exists(path_wind):
            print('Requesting wind data from renewables.ninja ...')
            wind_data = _request(session, config.renewables_ninja_api + 'data/wind', {
                'lat': latitude, 'lon': longitude,
                'date_from': f'{year}-01-01', 'date_to': f'{year}-12-31',
                'capacity': 1.0, 'height': config.reference_height_wind_data,
                'turbine': 'XANT M21 100', 'raw': 'true', 'format': 'json'}, 'wind')
            check_weather_data(wind_data, 'wind_speed', 'wind', 60)
            _write_cache(wind_data[['wind_speed']], path_wind)

    pv = _read_cache(path_pv, 'electricity', 'PV', 1.2)
    wind = _read_cache(path_wind, 'wind_speed', 'wind', 60)
    # renewables.ninja delivers UTC time stamps; the cache keeps them unchanged.
    return to_local_time(pv, longitude, utc_offset), to_local_time(wind, longitude, utc_offset)


def utc_offset_hours(longitude, offset=None):
    """
    Whole hours between local time and UTC: the given offset, else config.utc_offset_hours,
    else local solar time round(longitude / 15). Fractional offsets such as 5.75 (Nepal) are
    rounded to the nearest hour, because the data are hourly.
    """
    if offset is None:
        offset = config.utc_offset_hours
    if offset is None:
        offset = longitude / 15
    return int(math.floor(float(offset) + 0.5))


def to_local_time(series_utc, longitude, offset=None):
    """
    Shift an hourly series of one year from UTC to local time, so that hour h of the
    series matches hour h of the daily load profile. The values at the end of the
    year are moved to its beginning (and vice versa), so the series keeps 8760 values.
    """
    shift = utc_offset_hours(longitude, offset)
    return pd.Series(np.roll(series_utc.to_numpy(), shift), index=series_utc.index, name=series_utc.name)
