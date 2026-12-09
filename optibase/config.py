# -*- coding: utf-8 -*-
"""
OptiBase configuration.

All technical parameters, emission factors, weather-data settings and the three
predefined POWERBASE scenarios are defined in this file. Users adapt OptiBase to
their own equipment by editing the values below; the model code
(optibase/model.py) does not need to be changed.

Units are given in the comment of each variable. Decimal numbers use a dot.
Use float('inf') to remove an upper limit.

Copyright (C) 2025-2026 Leon Himmelsbach
Licensed under the GNU General Public License, version 3 or (at your option) any later
version (GPL-3.0-or-later, see LICENSE).
"""

# ---------------------------------------------------------------------------
# Diesel generator unit (default: ENDRESS ESE 608 DHG ES Diesel DIN Super Silent Plus)
# ---------------------------------------------------------------------------
kw_diesel_generator = 4.8              # active power of one unit in kW
kg_diesel_generator = 150              # weight of one unit in kg
# Emission factor in operation, well-to-wheel (same system boundary as the GLEC transport factors):
# fuel consumption from the data sheet (6 l in 5 h at 75 % load) times the GLEC factor for diesel.
fuel_consumption_diesel_generator = 6 / (5 * 0.75 * kw_diesel_generator)  # l/kWh (= 0.333)
density_diesel = 0.832                 # kg/l (GLEC Framework v3)
co2_diesel_well_to_wheel = 4.13        # kg CO2e per kg fossil diesel (GLEC Framework v3)
co2_emissions_diesel_generator = round(
    fuel_consumption_diesel_generator * density_diesel * co2_diesel_well_to_wheel * 1000)  # g CO2e/kWh (= 1145)
# For comparison: the data sheet states 829.69 g CO2/kWh (test cycle NRSC D2, combustion only).

# ---------------------------------------------------------------------------
# PV generator (default: Jackery SolarSaga 500 X)
# ---------------------------------------------------------------------------
kWp_pv_generator = 0.5                 # peak power of one module in kWp
kg_pv_generator = 10.5                 # weight of one module in kg
maximum_power_pv_generator = 60        # upper limit of the PV generator in kWp (float('inf') = no limit)
modular_power_pv_generator = 6         # expansion step in kWp (e.g. one pallet); 0 = continuous
tilt_pv_generator = 35                 # module tilt in degrees
azimuth_pv_generator = 180             # module azimuth in degrees (180 = facing the equator)
system_loss_pv_generator = 0.1         # system losses (0.1 = 10 %)

# ---------------------------------------------------------------------------
# Wind generator (default: KiteX Windcatcher)
# ---------------------------------------------------------------------------
kW_wind_generator = 0.2                # nominal power of one unit in kW
kg_wind_generator = 12                 # weight of one unit in kg
maximum_power_wind_generator = 2       # upper limit of the wind generator in kW (float('inf') = no limit)
modular_power_wind_generator = kW_wind_generator  # expansion step in kW; 0 = continuous
hub_height_wind_generator = 4          # hub height in m
roughness_factor = 0.25                # roughness length z0 in m (article, Table 3)
offset_boundary_layer = 0              # displacement height d in m (0 for large distances to obstacles,
                                       # otherwise about 70 % of the obstacle height)
reference_height_wind_data = 10        # height of the downloaded wind speed data in m

# Power curve of the wind turbine: wind speed bins [low, high) in m/s at hub height
# and the corresponding output relative to the nominal power (0...1).
# Wind speeds are rounded to 0.1 m/s before the bins are applied; speeds outside
# all bins give zero output (below cut-in and above cut-out).
wind_speed_ranges = [
    (0.0, 2.5), (2.5, 3.0), (3.0, 3.5), (3.5, 4.0), (4.0, 4.5), (4.5, 5.0),
    (5.0, 5.5),                        # bin added in v1.1 (was missing in v1.0)
    (5.5, 15.0),                       # rated output up to the end of the operating range
]
wind_power_curve = [
    0,          # 0.0 to < 2.5 m/s (below cut-in)
    25 / 200,   # 2.5 to < 3.0 m/s
    50 / 200,   # 3.0 to < 3.5 m/s
    80 / 200,   # 3.5 to < 4.0 m/s
    115 / 200,  # 4.0 to < 4.5 m/s
    145 / 200,  # 4.5 to < 5.0 m/s
    175 / 200,  # 5.0 to < 5.5 m/s  (between 145 W and the rated 200 W at 5.5 m/s)
    200 / 200,  # 5.5 to < 15.0 m/s (rated output; manufacturer: 200 W at 5.5 m/s,
                #                    operating range 2.5-15 m/s); no output from 15 m/s
]

# ---------------------------------------------------------------------------
# Battery storage system (default: ENDRESS ESS D 30/30)
# ---------------------------------------------------------------------------
kWh_battery = 30                       # usable capacity of one module in kWh
kg_battery = 900                       # weight of one module in kg
maximum_capacity_battery = 150         # upper limit of the total capacity in kWh (float('inf') = no limit)
modular_capacity_battery = kWh_battery # expansion step in kWh; 0 = continuous
discharge_power_battery = 30           # maximum discharging power of one module in kW
charge_power_battery = 16.67           # maximum charging power of one module in kW
efficiency_battery = 1.0               # round-trip efficiency (1.0 = lossless, as in v1.0)

# ---------------------------------------------------------------------------
# GHG emission intensity of transport, well-to-wheel, in g CO2e per tonne-km
# Source: Smart Freight Centre, GLEC Framework v3.0 (2023), Module 2; well-to-wheel values in g CO2e/tkm
# ---------------------------------------------------------------------------
co2_flight = 817   # aircraft, long haul (> 1500 km), unknown aircraft type
co2_truck = 210    # rigid truck 7.5-12 t gross vehicle weight, average/mixed load, diesel (Europe)
co2_train = 7      # European rail, electric traction, average/mixed load (EU mix 2020)
co2_ship = 94      # RoPax ferry >= 20,000 GT, marine diesel oil (truck carried on the ferry)

# ---------------------------------------------------------------------------
# Weather data (renewables.ninja)
# ---------------------------------------------------------------------------
# The API token is read from the environment variable RENEWABLES_NINJA_TOKEN.
# Alternatively, enter it here (do not publish a file that contains your token).
renewables_ninja_token = ''
renewables_ninja_api = 'https://www.renewables.ninja/api/'
weather_year = 2019                    # historical year used for PV and wind data
pv_dataset = 'merra2'                  # reanalysis dataset used by renewables.ninja
api_timeout = 60                       # seconds before a request is cancelled
weather_cache_directory = 'weather_cache'  # downloaded data are stored here and reused offline
                                       # (a relative path refers to the OptiBase program folder)
use_worst_case_period = True           # compare the period of use with neighbouring periods
                                       # and use the period with the lowest yield (see article)
# Time zone: renewables.ninja data are given in UTC, the load profile in local time.
# The weather data are shifted by the UTC offset of the local time at the location during the
# period of use (daylight saving time included), rounded to whole hours: e.g. 1 for CET,
# 2 for CEST, 6 for Nepal (UTC+5:45). Each scenario and the GUI set this offset; the value
# below is only used if none is given. None = local solar time, round(longitude / 15) hours.
# 0 keeps UTC (as in v1.0).
utc_offset_hours = None

# Hour of the first day at which the deployment starts (v1.0: 12, i.e. 12:00)
start_hour_first_day = 12

# Solver used by PyPSA
solver_name = 'highs'

# ---------------------------------------------------------------------------
# Predefined scenarios (POWERBASE Deliverable 2.1)
# Each load: (name, power in kW, list of active hours 0-23)
# Distances in km (outward and return transport included where applicable)
# ---------------------------------------------------------------------------
SCENARIOS = {
    1: {
        'name': 'Scenario 1: forest fire, Corsica (summer)',
        # POWERBASE D2.1, sub-scenario 1.1: BoO in Calvi (town centre), team of 55 persons, 4-6 weeks
        'latitude': 42.5672,
        'longitude': 8.7569,
        'utc_offset_hours': 2,         # CEST (summer time)
        'km_truck': 1760, 'km_flight': 0, 'km_ship': 500, 'km_train': 0,
        'start_date': '2025-06-03', 'end_date': '2025-07-08',
        'loads': [
            ('Computers/laptops + LED monitors', 0.18, [6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17]),
            ('Printer/scanner + microwave oven', 2.7, [12]),
            ('Battery chargers', 0.3, [17, 18, 19, 20]),
            ('Radios and charging stations', 0.1, list(range(5, 20))),
            ('Filtration pumps', 0.7, [5, 6, 7, 17, 18, 19]),
            ('Cellphone chargers', 0.02, list(range(2, 22))),
            ('Refrigerators + ventilation', 1.4, list(range(0, 24))),
            ('Outdoor lighting + lighting', 1.0, [18, 19, 20, 21, 22, 23]),
            ('Medical devices', 0.4, [13, 14]),
            ('Electric stove', 3.0, [6, 12, 13, 17, 18]),
        ],
    },
    2: {
        'name': 'Scenario 2: flood, Central Europe (winter)',
        # POWERBASE D2.1, sub-scenario 2.1: BoO in Hlucin near Ostrava, team of 50 persons
        'latitude': 49.8964984124631,
        'longitude': 18.197426065186807,
        'utc_offset_hours': 1,         # CET (winter time)
        'km_truck': 1800, 'km_flight': 0, 'km_ship': 0, 'km_train': 0,
        'start_date': '2025-01-10', 'end_date': '2025-02-14',
        'loads': [
            ('Command center + sanitary container', 9.0, list(range(0, 24))),
            ('Sleeping container', 16.0, [0, 1, 2, 3, 4, 5, 6, 19, 20, 21, 22, 23]),
            ('Storage tents', 2.0, [0, 1, 2, 3, 4, 5, 6, 19, 20, 21, 22, 23]),
            ('Security', 3.0, [0, 1, 2, 3, 4, 5, 6, 19, 20, 21, 22, 23]),
            ('Meeting tent', 2.0, list(range(7, 19))),
            ('Kitchen tent', 3.0, list(range(4, 20))),
            ('Canteen and recreation tent', 2.0, list(range(5, 21))),
            ('Water supply', 2.0, [5, 6, 7, 12, 13, 16, 17, 18]),
            ('Medical tents', 6.0, list(range(0, 24))),
            ('Miscellaneous (charging stations, small devices)', 2.0, list(range(0, 24))),
        ],
    },
    3: {
        'name': 'Scenario 3: earthquake, Nepal (spring)',
        # POWERBASE D2.1, sub-scenario 3.1: USAR team of 60 persons in Chautara; earthquake on 15 March,
        # BoO set up on day 3 (17 March), exit on day 17 (31 March)
        'latitude': 27.77656712430752,
        'longitude': 85.69584710831923,
        'utc_offset_hours': 6,         # Nepal Time UTC+5:45, rounded to whole hours
        'km_truck': 100, 'km_flight': 6800, 'km_ship': 0, 'km_train': 0,
        'start_date': '2025-03-17', 'end_date': '2025-03-31',
        'loads': [
            ('Command center', 2.2, list(range(4, 24))),
            ('Accommodation team', 0.7, list(range(7, 19))),
            ('Equipment storage area', 2.0, list(range(8, 16))),
            ('Medical unit', 0.5, [11, 12, 13, 14]),
            ('Dining and rest area', 2.5, list(range(8, 18))),
            ('Logistics and supplies', 0.7, list(range(7, 19))),
            ('Decontamination zone', 1.2, [11, 12, 16, 17, 18, 19]),
            ('Communication system', 1.0, list(range(0, 24))),
            ('Water and sanitary', 2.0, list(range(0, 24))),
            ('Mobility and transportation', 2.0, [8, 9, 12, 13, 17, 18]),
        ],
    },
}
