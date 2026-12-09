# OptiBase v1.1

OptiBase is an optimisation tool that helps plan the electricity supply of energy self-sufficient
accommodation (base camps) in international disaster response operations. It sizes a combination of
diesel generators, photovoltaic (PV) generators, small wind turbines and battery storage so that the
**total CO2 emissions from transport and operation are as low as possible**, and it compares the
result with the conventional diesel-only supply.

OptiBase was developed for the EU project POWERBASE and is described in:

> Himmelsbach, L., Schlierkamp, J., Nebel, A. (2026). OptiBase - Optimization tool for reducing emissions from
> energy self-sufficient accommodation in international disaster response operations.
> *Open Research Europe*, version 2. <https://doi.org/10.12688/openreseurope.20930.2>
>
> Version 1 of the article: <https://doi.org/10.12688/openreseurope.20930.1>

## Contents

| File / folder | Purpose |
|---|---|
| `OptiBase.py` | Starts the graphical user interface (GUI) |
| `run_scenarios.py` | Reproduces all results of the article with one command (no GUI) |
| `optibase/config.py` | **All parameters**: equipment data, emission factors, weather settings, scenarios |
| `optibase/model.py` | Load profile, weather processing, the two PyPSA energy systems, results |
| `optibase/weather.py` | Download and caching of weather data from renewables.ninja |
| `optibase/gui.py` | Graphical user interface (tkinter) |
| `weather_cache/` | Downloaded weather data (created automatically) |

## Installation

1. Install Python 3.12, 3.13 or 3.14 (tested with 3.12): <https://www.python.org/downloads/>.
   On Windows, tick "Add Python to PATH" during installation.
2. Download OptiBase (Zenodo or GitHub) and unpack it.
3. Open a terminal (Windows: PowerShell) in the OptiBase folder and install the required packages:

   ```
   python -m venv .venv
   .venv\Scripts\activate
   python -m pip install -r requirements.txt
   ```

   On Linux and macOS, use `source .venv/bin/activate` instead of the second line.

   If PowerShell refuses to run the activation script, see the PowerShell documentation on execution
   policies, or call the packages without activation: `.venv\Scripts\python -m pip install -r requirements.txt`
   and `.venv\Scripts\python OptiBase.py`.

The open-source solver HiGHS is installed automatically with the package `highspy`; no commercial
solver is required.

## API token for weather data (renewables.ninja)

OptiBase uses hourly PV and wind data from [renewables.ninja](https://www.renewables.ninja), calculated from the
MERRA-2 reanalysis and licensed under CC BY-NC 4.0 (non-commercial use with attribution). A free
account and a personal API token are required **once per location**; afterwards the data are stored
in `weather_cache/` and OptiBase works offline.

1. Register at <https://www.renewables.ninja/register> and log in.
2. Open your profile (<https://www.renewables.ninja/profile>) and copy the API token.
3. Store the token as environment variable `RENEWABLES_NINJA_TOKEN`:
   - Windows (PowerShell, permanent for the user): `setx RENEWABLES_NINJA_TOKEN "your-token"`
     and open a new terminal afterwards.
   - Linux/macOS (current terminal): `export RENEWABLES_NINJA_TOKEN="your-token"`

   Alternatively, enter the token in `optibase/config.py` (`renewables_ninja_token`). Do not publish or
   share a configuration file that contains your token.

renewables.ninja limits the number of requests per hour for registered users (see the website). One
OptiBase calculation for a new location needs two requests (PV and wind).

## Use

**Graphical user interface**

```
python OptiBase.py
```

Select one of the predefined scenarios or enter your own data (coordinates, UTC offset of the local
time during the deployment, transport distances, loads and their active hours, period of use) and click *Start Calculation*. The results can be saved
as CSV files (*Save results*), including the hourly dispatch of the optimised system.

**Reproducing the results of the article**

```
python run_scenarios.py
```

calculates Scenarios 1-3 and the sensitivity analysis and writes all tables, figures and values to
`results/` (see `results/README.txt`). The files `timeseries_scenario_*.csv` contain hourly values derived
from the renewables.ninja data (CC BY-NC 4.0); they are for local use and are not published with the results.

## Configuration

All parameters are set in `optibase/config.py`; the model code does not need to be changed. The most
important ones:

| Parameter | Default | Meaning |
|---|---|---|
| `kw_diesel_generator`, `kg_diesel_generator` | 4.8 kW, 150 kg | Size and weight of one diesel generator unit |
| `co2_emissions_diesel_generator` | 1,145 g CO2e/kWh | Emissions per kWh generated, well-to-wheel; calculated from `fuel_consumption_diesel_generator` (0.333 l/kWh), `density_diesel` (0.832 kg/l) and `co2_diesel_well_to_wheel` (4.13 kg CO2e/kg) |
| `kWp_pv_generator`, `kg_pv_generator` | 0.5 kWp, 10.5 kg | PV module (unit) |
| `maximum_power_pv_generator` | 60 kWp | Upper limit of the PV generator (`float('inf')` = none) |
| `modular_power_pv_generator` | 6 kWp | Expansion step (e.g. one pallet) |
| `kW_wind_generator`, `kg_wind_generator` | 0.2 kW, 12 kg | Wind turbine (unit) |
| `maximum_power_wind_generator` | 2 kW | Upper limit of the wind generator |
| `hub_height_wind_generator` | 4 m | Hub height |
| `roughness_factor` | 0.25 m | Roughness length z0 of the site (article, Table 3) |
| `wind_speed_ranges`, `wind_power_curve` | | Power curve of the wind turbine |
| `kWh_battery`, `kg_battery` | 30 kWh, 900 kg | Battery module |
| `discharge_power_battery`, `charge_power_battery` | 30 kW, 16.67 kW | Maximum discharging / charging power per module |
| `maximum_capacity_battery` | 150 kWh | Upper limit of the battery capacity |
| `efficiency_battery` | 1.0 | Round-trip efficiency |
| `co2_flight`, `co2_truck`, `co2_train`, `co2_ship` | 817, 210, 7, 94 g/tkm | Transport emission intensities (GLEC Framework v3) |
| `use_worst_case_period` | True | Use the period with the lowest yield among neighbouring periods |
| `utc_offset_hours` | None | UTC offset of the local time, used if none is entered in the GUI or scenario; None = local solar time, round(longitude / 15) |
| `start_hour_first_day` | 12 | Hour at which the deployment starts on the first day |
| `SCENARIOS` | | The three POWERBASE scenarios |

## Troubleshooting

| Message | Cause and remedy |
|---|---|
| *No renewables.ninja API token found* | Set `RENEWABLES_NINJA_TOKEN` (see above) and restart the terminal. |
| *renewables.ninja rejected the API token (HTTP 401/403)* | Token mistyped or expired: copy it again from your profile. |
| *The request limit of renewables.ninja has been reached (HTTP 429)* | Wait about one hour and try again. |
| *No connection to renewables.ninja* | No internet: locations calculated before still work from `weather_cache/`. |
| *... data incomplete*, *missing values* or *Implausible ... values* | Incomplete or damaged download: delete the files of this location in `weather_cache/` and calculate again. |
| *The start date must not be after the end date* and other input messages | Correct the input as described in the message. |
| *Optimisation failed* | Usually inconsistent limits in `config.py` (e.g. negative values). Restore the defaults. |

## Licence and citation

OptiBase is free software under the GNU General Public License, version 3 or any later version
(GPL-3.0-or-later, file `LICENSE`).
Weather data: renewables.ninja (Pfenninger & Staffell 2016; Staffell & Pfenninger 2016); please observe
its terms of use. Please cite the article above and the archived software version (Zenodo DOI) when you
use OptiBase.
