# Changelog

## v1.1.0 (2026) - revision for Open Research Europe, version 2 of the article

Archived on Zenodo: [LEON HIMMELSBACH: DOI v1.1]. The results of version 2 of the article were calculated with
this version (`python run_scenarios.py`).

### Corrections (these change the results)

- **Scenario presets follow POWERBASE Deliverable 2.1** (public, see `config.py`). Scenario 1: BoO in Calvi
  (sub-scenario 1.1) instead of coordinates in the Asco Valley; electric stove 5 h per day. Scenario 2: medical
  tents 6 kW and small devices 2 kW around the clock instead of 3 kW; the load "Accommodation team" (0.7 kW),
  which is not part of D2.1, was removed (peak load 45.0 kW instead of 40.0 kW). Scenario 3: period of use
  17-31 March (day 3 to day 17 after the earthquake on 15 March) instead of 13-30 March; command centre 20 h and
  equipment storage 8 h per day.

- **Weather data in local time.** renewables.ninja delivers hourly data with UTC time stamps, whereas
  the load profile is entered in local time. v1.0 combined both without conversion, so in Scenario 3
  (Nepal, UTC+5:45) the PV output was shifted by about six hours against the load. v1.1 shifts the weather
  data by the UTC offset of the local time at the site during the deployment, rounded to whole hours. The
  offset is a new input field of the GUI and is set for each scenario (Scenario 1: 2 h, CEST; Scenario 2: 1 h,
  CET; Scenario 3: 6 h, Nepal Time UTC+5:45). Without an entry, `utc_offset_hours` in `config.py` is used
  (default None = local solar time, round(longitude / 15) hours); an offset of 0 reproduces v1.0.

- **Battery charging limit is enforced.** In v1.0 the battery was modelled as a `Store` plus a `Link`.
  The link capacity was extendable without cost, so its `p_min_pu = -0.56` did not limit the charging
  power (with hourly time steps, charging was only bounded by the capacity, i.e. 1 C). v1.1 models the
  battery as a PyPSA `StorageUnit` with an energy-to-power ratio of 1 h (30 kWh / 30 kW; for the transport
  emissions per module see "Exact transport emissions") and a charging limit of 16.67/30 = 0.556 of the discharging power
  (`p_min_pu`). 16.67 kW is the charging power that follows from the charging time of 1.8 h given by the
  manufacturer (30 kWh / 1.8 h).
- **Wind power curve as specified by the manufacturer.** v1.0 had no bin for 5.0-5.5 m/s, so the turbine
  produced nothing at these wind speeds, and it reduced the output between 12.5 and 14.5 m/s. v1.1 adds the bin
  (175 W of 200 W, between 145 W and the rated output) and keeps the rated 200 W up to 15 m/s, the end of the
  operating range stated by the manufacturer (200 W at 5.5 m/s, operating range 2.5-15 m/s). Wind speeds are
  rounded to 0.1 m/s before the bins are applied.
- **Exact transport emissions.** v1.0 calculated the transport factor with the rounded-up number of
  units per MW (ceil(1/unit size) x weight), which overestimated the specific weight of the diesel generator
  units (209 instead of 208.33 units per MW, +0.3 %) and of the battery modules (34 instead of 33.33 modules
  per MW, +2 %); for PV modules and wind turbines the number is exact. v1.1 uses the exact specific weight
  (weight / unit size).
- **Transport emission intensities checked against the GLEC Framework v3.** Ship: 94 g CO2e/tkm (RoPax ferry
  of 20,000 GT and more, marine diesel oil; the equipment of Scenario 1 is carried by truck on the ferry to
  Corsica). v1.0 used 89, which GLEC gives for container ships per TEU-km, not per tonne-km, and Table 2 of
  article version 1 listed 27 (inland waterway container vessel). Truck: the value 210 g CO2e/tkm belongs to
  rigid trucks of 7.5-12 t gross vehicle weight (Table 2 of article version 1 named 3.5-7 t); the value is
  unchanged, and the comment in `config.py` now names the GLEC category.
- **Diesel emission factor well-to-wheel.** v1.0 used the CO2 value of the data sheet (829.69 g CO2/kWh, test
  cycle NRSC D2), which covers combustion only, while the transport factors are well-to-wheel. v1.1 derives the
  factor from the data-sheet fuel consumption (6 l in 5 h at 75 % load = 0.333 l/kWh) and the GLEC v3 factor
  for fossil diesel (0.832 kg/l, 4.13 kg CO2e/kg): 1,145 g CO2e/kWh (new parameters
  `fuel_consumption_diesel_generator`, `density_diesel`, `co2_diesel_well_to_wheel`).

### New functions

- Absolute emissions of the optimised system (transport, operation, total) are shown in the GUI, not
  only the reductions.
- Results can be saved as CSV (summary and hourly dispatch).
- `run_scenarios.py` reproduces all results, tables and figures of the article with one command,
  including the sensitivity analysis.
- Weather data are cached in `weather_cache/` and reused offline.
- The renewables.ninja API token is read from the environment variable `RENEWABLES_NINJA_TOKEN`
  (no token in the source code any more).
- Clear error messages for missing or invalid token, request limit (HTTP 429), missing internet
  connection, incomplete or damaged weather data (with the name of the cache file to delete) and invalid
  input (dates, negative or non-numeric values, UTC offset, no load active in the period of use). Input and
  weather data are checked before any optimisation.
- Weather cache relative to the program folder (works from any working directory), written in one step so
  that an interrupted download leaves no damaged file.
- `results/README.txt` lists the SHA-256 checksums of the weather data files used. The hourly time series
  (`timeseries_scenario_*.csv`) are derived from renewables.ninja data (CC BY-NC 4.0) and are therefore not
  published with the results.

### Restructuring (no change of results)

- Code split into modules: `config.py` (all parameters), `model.py`, `weather.py`, `gui.py`.
  The parameter names of v1.0 are kept.
- PV orientation, system losses, reference height of the wind data, weather year and solver are
  configurable.
- Selection of the worst-case weather period rewritten with day indices instead of date strings
  (identical results, checked against v1.0 for 14 periods of use with real weather data); a leap year can be used as weather
  year, and periods of use of up to 366 days are accepted.
- Solver options specific to HiGHS are only passed to HiGHS, so other solvers can be configured.
- Python 3.12 to 3.14 is required (tested with 3.12) (pinned package versions in `requirements.txt`).
- Licence statement in all files: GPL-3.0-or-later (as in v1.0).
- The article refers to functions and variables instead of line numbers.

## v1.0.0 (2025)

First version, published with version 1 of the article. Zenodo: https://doi.org/10.5281/zenodo.15746909.
