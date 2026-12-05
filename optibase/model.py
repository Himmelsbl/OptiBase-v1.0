# -*- coding: utf-8 -*-
"""
OptiBase model: load profile, weather processing, emission factors and the two
PyPSA energy systems (actual system and new system).

The functions in this module contain no user interface code, so they can be used
from the graphical user interface (optibase/gui.py) and from scripts
(run_scenarios.py) alike.

Copyright (C) 2025-2026 Leon Himmelsbach
Licensed under the GNU General Public License, version 3 or (at your option) any later
version (GPL-3.0-or-later, see LICENSE).
"""
import calendar
import logging
import math
import warnings
from dataclasses import dataclass, field, asdict
from datetime import date, datetime

import numpy as np
import pandas as pd
import pypsa

from . import config

# PyPSA 1.x announces future changes of its defaults (string dtype, objective constant);
# they do not affect OptiBase results and would only confuse users.
warnings.filterwarnings('ignore', category=FutureWarning, module=r'pypsa(\.|$)')


class InputError(Exception):
    """Raised when the user input is incomplete or inconsistent."""


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------
@dataclass
class Inputs:
    """User input of one calculation (corresponds to the input mask of the GUI)."""
    latitude: float
    longitude: float
    km_truck: float
    km_flight: float
    km_ship: float
    km_train: float
    start_date: str              # 'YYYY-MM-DD', included
    end_date: str                # 'YYYY-MM-DD', included
    loads: list = field(default_factory=list)   # [(name, power in kW, [active hours])]
    utc_offset_hours: float = None   # UTC offset of the local time in h; None = config value

    @classmethod
    def from_scenario(cls, number):
        s = config.SCENARIOS[number]
        return cls(latitude=s['latitude'], longitude=s['longitude'], km_truck=s['km_truck'],
                   km_flight=s['km_flight'], km_ship=s['km_ship'], km_train=s['km_train'],
                   start_date=s['start_date'], end_date=s['end_date'],
                   loads=[(n, p, list(h)) for n, p, h in s['loads']],
                   utc_offset_hours=s.get('utc_offset_hours'))

    def check(self):
        """Check the input; raise InputError with a message for the user."""
        numbers = [('latitude', self.latitude), ('longitude', self.longitude),
                   ('km by truck', self.km_truck), ('km by airplane', self.km_flight),
                   ('km by ship', self.km_ship), ('km by train', self.km_train)]
        numbers += [(f'power of load "{name}"', p) for name, p, _ in self.loads]
        if self.utc_offset_hours is not None:
            numbers.append(('UTC offset', self.utc_offset_hours))
        for label, value in numbers:
            if not isinstance(value, (int, float)) or not math.isfinite(value):
                raise InputError(f'Please enter a finite number for "{label}".')
        if not -90 <= self.latitude <= 90 or not -180 <= self.longitude <= 180:
            raise InputError('Latitude must be between -90 and 90 degrees, longitude between -180 and 180 degrees.')
        for name, value in (('truck', self.km_truck), ('airplane', self.km_flight),
                            ('ship', self.km_ship), ('train', self.km_train)):
            if value < 0:
                raise InputError(f'Transport distance by {name} must not be negative.')
        start, end = _to_date(self.start_date), _to_date(self.end_date)
        if start > end:
            raise InputError('The start date must not be after the end date.')
        if (end - start).days + 1 > 366:
            raise InputError('The period of use must not exceed one year (366 days).')
        if self.utc_offset_hours is not None and not -12 <= self.utc_offset_hours <= 14:
            raise InputError('The UTC offset must be between -12 and +14 hours.')
        if any(p < 0 for _, p, _ in self.loads):
            raise InputError('Electrical loads must not be negative.')
        if max(hourly_profile_kw(self.loads)) <= 0:
            raise InputError('The load profile is empty: enter at least one load and activate its hours.')
        if load_profile_mw(self).max() <= 0:
            raise InputError('No load is active in the period of use (on the first day the calculation '
                             f'starts at {config.start_hour_first_day}:00).')


def _to_date(text):
    return datetime.strptime(text, '%Y-%m-%d').date()


# ---------------------------------------------------------------------------
# Load profile
# ---------------------------------------------------------------------------
def hourly_profile_kw(loads):
    """Daily load profile in kW (24 values): sum of all loads in their active hours."""
    profile = np.zeros(24)
    for _, power_kw, hours in loads:
        for hour in hours:
            profile[hour] += power_kw
    return profile


def period_days(inputs):
    """Length of the period of use in days (start and end date included)."""
    return (_to_date(inputs.end_date) - _to_date(inputs.start_date)).days + 1


def snapshots(inputs):
    """Hourly time stamps of the simulation: start date 12:00 until end date 23:00."""
    start = pd.Timestamp(inputs.start_date) + pd.Timedelta(hours=config.start_hour_first_day)
    end = pd.Timestamp(inputs.end_date) + pd.Timedelta(hours=23)
    return pd.date_range(start, end, freq='h')


def load_profile_mw(inputs):
    """Electrical load in MW for each snapshot (the daily profile repeated for every day)."""
    days = period_days(inputs)
    values = np.tile(hourly_profile_kw(inputs.loads), days)[config.start_hour_first_day:] / 1000
    return pd.Series(values, index=snapshots(inputs), name='load')


# ---------------------------------------------------------------------------
# Transport emissions
# ---------------------------------------------------------------------------
def transport_factor(weight_kg, size, inputs):
    """
    Specific transport emissions in t CO2e per MW of installed power (battery: discharging power).

    weight_kg : weight of one unit in kg
    size      : power of one unit in kW (battery: discharging power of one module)
    The factor is the specific weight (t per MW) times the sum over all transport modes of
    distance (km) x emission intensity (t CO2e per tkm), see article, Equations 3 and 4.
    """
    specific_weight_t_per_mw = (weight_kg / 1000) / (size / 1000)
    tkm_emissions = (inputs.km_flight * config.co2_flight + inputs.km_truck * config.co2_truck
                     + inputs.km_train * config.co2_train + inputs.km_ship * config.co2_ship) * 1e-6
    return specific_weight_t_per_mw * tkm_emissions


# ---------------------------------------------------------------------------
# Weather processing
# ---------------------------------------------------------------------------
def hub_height_wind_speed(wind_speed_reference):
    """Convert wind speed from the reference height to hub height (logarithmic profile, article, Equation 5)."""
    z0 = config.roughness_factor
    d = config.offset_boundary_layer
    h1 = config.reference_height_wind_data
    h2 = config.hub_height_wind_generator
    return wind_speed_reference * np.log((h2 - d) / z0) / np.log((h1 - d) / z0)


def wind_power_curve(wind_speed_hub):
    """Output of the wind turbine relative to its nominal power for each wind speed (power curve)."""
    speed = np.round(np.asarray(wind_speed_hub, dtype=float), 1)
    conditions = [(speed >= low) & (speed < high) for low, high in config.wind_speed_ranges]
    return np.select(conditions, config.wind_power_curve, default=0.0)


def number_of_comparison_periods(days):
    """Number of periods compared (period of use included), depending on its length in days (Figure 5)."""
    if days <= 1:
        return 31
    if days <= 5:
        return {2: 15, 3: 11, 4: 9, 5: 7}[days]
    if days <= 9:
        return 5
    if days <= 29:
        return 3
    return 1


def _day_of_weather_year(day):
    """Day index of the same calendar day in the weather year (29 February -> 28 February
    if the weather year is not a leap year)."""
    year = config.weather_year
    if day.month == 2 and day.day == 29 and not calendar.isleap(year):
        day = day.replace(day=28)
    return (date(year, day.month, day.day) - date(year, 1, 1)).days


def weather_window(series, start_index, days):
    """Hourly values of `days` days starting at day `start_index` (wraps around the year end)."""
    values = series.to_numpy()
    hours = (np.arange(days * 24) + start_index * 24) % len(values)
    return values[hours]


def select_weather_period(series, inputs, worst_case=None):
    """
    Weather data for the period of use.

    For periods shorter than 30 days, the period of use is compared with neighbouring
    periods of the same length before and after it (Figure 5); the period with the lowest
    total yield is used ("worst case"). Returns the values for the snapshots and the
    offset (in periods) of the selected window relative to the period of use.
    """
    if worst_case is None:
        worst_case = config.use_worst_case_period
    days = period_days(inputs)
    start_index = _day_of_weather_year(_to_date(inputs.start_date))
    n = number_of_comparison_periods(days) if worst_case else 1
    half = (n - 1) // 2
    best_offset, best_values, best_sum = 0, None, np.inf
    for offset in range(-half, half + 1):
        values = weather_window(series, start_index + offset * days, days)
        total = values.sum()
        if total < best_sum:   # strict: the earliest window wins in case of equal sums
            best_offset, best_values, best_sum = offset, values, total
    return best_values[config.start_hour_first_day:], best_offset


# ---------------------------------------------------------------------------
# Energy systems
# ---------------------------------------------------------------------------
def build_actual_network(inputs):
    """Actual system: electrical bus, load and diesel generator units (Figure 3)."""
    n = pypsa.Network()
    n.set_snapshots(snapshots(inputs))
    n.add('Carrier', 'electricity')
    n.add('Bus', 'electricity', carrier='electricity')
    n.add('Load', 'electrical_load', bus='electricity', carrier='electricity',
          p_set=load_profile_mw(inputs))
    n.add('Generator', 'Dieselgenerator', bus='electricity', carrier='electricity',
          p_nom_extendable=True, p_nom_mod=config.kw_diesel_generator / 1000,
          capital_cost=transport_factor(config.kg_diesel_generator, config.kw_diesel_generator, inputs),
          marginal_cost=config.co2_emissions_diesel_generator / 1000)   # t CO2 per MWh
    return n


def battery_parameters():
    """Battery as PyPSA StorageUnit: power in MW, energy-to-power ratio and charging limit."""
    max_hours = config.kWh_battery / config.discharge_power_battery          # h (1 h for 30 kWh / 30 kW)
    p_min_pu = -config.charge_power_battery / config.discharge_power_battery  # -0.556 for 16.67 / 30 kW
    p_nom_max = config.maximum_capacity_battery / max_hours / 1000            # MW
    p_nom_mod = config.modular_capacity_battery / max_hours / 1000            # MW per module
    return max_hours, p_min_pu, p_nom_max, p_nom_mod


def build_new_network(inputs, pv_per_unit, wind_per_unit):
    """New system: actual system plus PV generator, wind generator and battery storage (Figure 4)."""
    n = build_actual_network(inputs)
    n.add('Generator', 'PV-Generator', bus='electricity', carrier='electricity',
          p_nom_extendable=True, p_nom_max=config.maximum_power_pv_generator / 1000,
          p_nom_mod=config.modular_power_pv_generator / 1000, p_max_pu=pv_per_unit,
          capital_cost=transport_factor(config.kg_pv_generator, config.kWp_pv_generator, inputs),
          marginal_cost=0)
    n.add('Generator', 'Windturbine', bus='electricity', carrier='electricity',
          p_nom_extendable=True, p_nom_max=config.maximum_power_wind_generator / 1000,
          p_nom_mod=config.modular_power_wind_generator / 1000, p_max_pu=wind_per_unit,
          capital_cost=transport_factor(config.kg_wind_generator, config.kW_wind_generator, inputs),
          marginal_cost=0)
    max_hours, p_min_pu, p_nom_max, p_nom_mod = battery_parameters()
    n.add('StorageUnit', 'Battery', bus='electricity', carrier='electricity',
          p_nom_extendable=True, p_nom_max=p_nom_max, p_nom_mod=p_nom_mod,
          max_hours=max_hours, p_max_pu=1.0, p_min_pu=p_min_pu,
          efficiency_store=np.sqrt(config.efficiency_battery),
          efficiency_dispatch=np.sqrt(config.efficiency_battery),
          state_of_charge_initial=0, cyclic_state_of_charge=False,
          # transport emissions per MW of discharging power = per module weight / module power
          capital_cost=transport_factor(config.kg_battery, config.discharge_power_battery, inputs),
          marginal_cost=0)
    return n


def optimise(network, verbose=False):
    """Minimise total CO2 emissions (transport + operation) with the configured solver."""
    level = logging.INFO if verbose else logging.WARNING
    for name in ('pypsa', 'linopy'):
        logging.getLogger(name).setLevel(level)
    # 'output_flag' is a HiGHS option; other solvers get their default options
    options = {'output_flag': bool(verbose)} if config.solver_name.lower() == 'highs' else {}
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', FutureWarning)
        status, condition = network.optimize(solver_name=config.solver_name,
                                             solver_options=options,
                                             include_objective_constant=False)
    if status != 'ok':
        raise RuntimeError(f'Optimisation failed: status {status}, condition {condition}')
    return network


# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------
@dataclass
class Results:
    # actual system
    peak_load_kw: float
    energy_demand_kwh: float
    actual_diesel_kw: float
    actual_diesel_units: int
    actual_co2_transport_t: float
    actual_co2_operation_t: float
    actual_co2_total_t: float
    # new system
    new_diesel_kw: float
    new_diesel_units: int
    new_pv_kwp: float
    new_pv_units: int
    new_wind_kw: float
    new_wind_units: int
    new_battery_kwh: float
    new_battery_units: int
    new_co2_transport_t: float
    new_co2_operation_t: float
    new_co2_total_t: float
    # energy balance of the new system
    new_diesel_energy_kwh: float
    new_pv_energy_kwh: float
    new_wind_energy_kwh: float
    new_battery_discharge_kwh: float
    max_charging_power_per_module_kw: float
    # reductions (positive = less CO2 in the new system)
    reduction_total_t: float
    reduction_total_percent: float
    reduction_transport_t: float
    reduction_transport_percent: float
    reduction_operation_t: float
    reduction_operation_percent: float
    # weather window used (offset in periods relative to the period of use)
    pv_window_offset: int = 0
    wind_window_offset: int = 0

    def as_dict(self):
        return asdict(self)


def _emissions(n):
    """Transport and operational emissions of an optimised network in t CO2e."""
    transport = (n.generators.p_nom_opt * n.generators.capital_cost).sum()
    if len(n.storage_units):
        transport += (n.storage_units.p_nom_opt * n.storage_units.capital_cost).sum()
    operation = (n.generators_t.p * n.generators.marginal_cost).sum().sum()
    return float(transport), float(operation)


def _percent(new, old):
    return float((1 - new / old) * 100) if old else float('nan')


def summarise(inputs, n_actual, n_new, pv_offset=0, wind_offset=0):
    """Collect the results of both systems in a Results object."""
    load = load_profile_mw(inputs)
    a_tr, a_op = _emissions(n_actual)
    n_tr, n_op = _emissions(n_new)
    gen = n_new.generators.p_nom_opt * 1000
    max_hours = config.kWh_battery / config.discharge_power_battery
    battery_kw = float(n_new.storage_units.p_nom_opt['Battery'] * 1000)
    battery_kwh = battery_kw * max_hours
    battery_units = int(round(battery_kwh / config.kWh_battery))
    storage_p = n_new.storage_units_t.p['Battery'] * 1000 if len(n_new.storage_units_t.p.columns) else pd.Series(0, index=load.index)
    max_charge = float(-storage_p.min()) / battery_units if battery_units else 0.0
    actual_kw = float(n_actual.generators.p_nom_opt['Dieselgenerator'] * 1000)
    return Results(
        peak_load_kw=float(load.max() * 1000),
        energy_demand_kwh=float(load.sum() * 1000),
        actual_diesel_kw=actual_kw,
        actual_diesel_units=int(round(actual_kw / config.kw_diesel_generator)),
        actual_co2_transport_t=a_tr, actual_co2_operation_t=a_op, actual_co2_total_t=a_tr + a_op,
        new_diesel_kw=float(gen['Dieselgenerator']),
        new_diesel_units=int(round(gen['Dieselgenerator'] / config.kw_diesel_generator)),
        new_pv_kwp=float(gen['PV-Generator']),
        new_pv_units=int(round(gen['PV-Generator'] / config.kWp_pv_generator)),
        new_wind_kw=float(gen['Windturbine']),
        new_wind_units=int(round(gen['Windturbine'] / config.kW_wind_generator)),
        new_battery_kwh=battery_kwh, new_battery_units=battery_units,
        new_co2_transport_t=n_tr, new_co2_operation_t=n_op, new_co2_total_t=n_tr + n_op,
        new_diesel_energy_kwh=float(n_new.generators_t.p['Dieselgenerator'].sum() * 1000),
        new_pv_energy_kwh=float(n_new.generators_t.p['PV-Generator'].sum() * 1000),
        new_wind_energy_kwh=float(n_new.generators_t.p['Windturbine'].sum() * 1000),
        new_battery_discharge_kwh=float(storage_p.clip(lower=0).sum()),
        max_charging_power_per_module_kw=max_charge,
        reduction_total_t=(a_tr + a_op) - (n_tr + n_op),
        reduction_total_percent=_percent(n_tr + n_op, a_tr + a_op),
        reduction_transport_t=a_tr - n_tr,
        reduction_transport_percent=_percent(n_tr, a_tr),
        reduction_operation_t=a_op - n_op,
        reduction_operation_percent=_percent(n_op, a_op),
        pv_window_offset=pv_offset, wind_window_offset=wind_offset,
    )


def run(inputs, pv_series=None, wind_series=None, verbose=False, worst_case=None):
    """
    Complete calculation: check input, get weather data, optimise both systems.

    pv_series / wind_series: hourly series of the weather year in the local time of the
    deployment (PV output per kWp and wind speed at the reference height), as returned by
    get_weather_data. If omitted, they are taken from renewables.ninja or the weather cache
    (optibase/weather.py). Input and weather data are checked before any optimisation.
    Returns (Results, actual network, new network).
    """
    inputs.check()
    if pv_series is None or wind_series is None:
        from .weather import get_weather_data
        pv_series, wind_series = get_weather_data(inputs.latitude, inputs.longitude,
                                                  inputs.utc_offset_hours)
    wind_pu_year = pd.Series(wind_power_curve(hub_height_wind_speed(wind_series.to_numpy())),
                             index=wind_series.index)
    pv_pu, pv_offset = select_weather_period(pv_series, inputs, worst_case)
    wind_pu, wind_offset = select_weather_period(wind_pu_year, inputs, worst_case)
    n_actual = optimise(build_actual_network(inputs), verbose)
    n_new = optimise(build_new_network(inputs, pv_pu, wind_pu), verbose)
    return summarise(inputs, n_actual, n_new, pv_offset, wind_offset), n_actual, n_new
