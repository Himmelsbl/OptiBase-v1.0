# -*- coding: utf-8 -*-
"""
Reproduce all results of the OptiBase article (Version 2) with one command:

    python run_scenarios.py                 # real weather data (renewables.ninja token required once)

The script calculates the three POWERBASE scenarios and the one-at-a-time sensitivity
analysis and writes tables, figures and the values quoted in the article to the folder
results/ (see results/README.txt).

Copyright (C) 2025-2026 Leon Himmelsbach
Licensed under the GNU General Public License, version 3 or (at your option) any later
version (GPL-3.0-or-later, see LICENSE).
"""
import argparse
import copy
import json
import os
from contextlib import contextmanager

import numpy as np
import pandas as pd

from optibase import __version__, config, model
from optibase.weather import cache_files, get_weather_data, sha256

AIR_DISTANCES = [0, 500, 1000, 1500, 2000, 3000, 4000, 5000, 6800]
ROUGHNESS = [0.03, 0.25, 1.0]


@contextmanager
def override(**values):
    """Temporarily change configuration values (one-at-a-time sensitivity analysis)."""
    old = {key: getattr(config, key) for key in values}
    for key, value in values.items():
        setattr(config, key, value)
    try:
        yield
    finally:
        for key, value in old.items():
            setattr(config, key, value)


def with_peak_increase(inputs, factor=0.2):
    """Copy of the input with the load in the daily peak hour increased by `factor`."""
    changed = copy.deepcopy(inputs)
    profile = model.hourly_profile_kw(inputs.loads)
    peak_hour = int(np.argmax(profile))
    changed.loads.append(('peak increase', factor * profile[peak_hour], [peak_hour]))
    return changed


def cell(r, units=False):
    """Table 6 cell: reduction of total emissions and optimal PV / wind / battery size."""
    text = f'{r.reduction_total_percent:.1f} % ({r.new_pv_kwp:.0f} / {r.new_wind_kw:.1f} / {r.new_battery_kwh:.0f})'
    if units:
        text += f'; diesel units {r.actual_diesel_units} / {r.new_diesel_units}'
    return text


def has_renewables(r):
    return (r.new_pv_kwp + r.new_wind_kw + r.new_battery_kwh) > 1e-6


def row(case, scenario, value, r):
    return {
        'case': case, 'scenario': scenario, 'value': value,
        'peak_load_kW': r.peak_load_kw, 'diesel_units_actual': r.actual_diesel_units,
        'CO2_actual_t': r.actual_co2_total_t,
        'diesel_units_new': r.new_diesel_units, 'PV_kWp': r.new_pv_kwp, 'wind_kW': r.new_wind_kw,
        'battery_kWh': r.new_battery_kwh, 'CO2_new_t': r.new_co2_total_t,
        'reduction_t': r.reduction_total_t, 'reduction_percent': r.reduction_total_percent,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', default='results', help='output folder (default: results)')
    parser.add_argument('--no-sensitivity', action='store_true', help='only calculate the three scenarios')
    args = parser.parse_args()
    os.makedirs(args.out, exist_ok=True)
    out = lambda name: os.path.join(args.out, name)  # noqa: E731

    weather = {}
    for s in (1, 2, 3):
        sc = config.SCENARIOS[s]
        weather[s] = get_weather_data(sc['latitude'], sc['longitude'], sc['utc_offset_hours'])

    def calc(inputs, s, **kwargs):
        pv, wind = weather[s]
        return model.run(inputs, pv, wind, **kwargs)

    # ------------------------------------------------------------- scenarios
    base, values, plaus = {}, {}, []
    for s in (1, 2, 3):
        inputs = model.Inputs.from_scenario(s)
        r, n_actual, n_new = calc(inputs, s)
        base[s] = r
        print(f'Scenario {s}: actual {r.actual_co2_total_t:.2f} t, new {r.new_co2_total_t:.2f} t, '
              f'reduction {r.reduction_total_percent:.1f} %')
        series = pd.concat([model.load_profile_mw(inputs).rename('load_MW'),
                            n_new.generators_t.p.add_suffix('_MW'),
                            n_new.storage_units_t.p.add_suffix('_MW'),
                            n_new.storage_units_t.state_of_charge.add_suffix('_SOC_MWh')], axis=1)
        series.to_csv(out(f'timeseries_scenario_{s}.csv'), index_label='time')
        # plausibility check: hand calculation of the actual system
        load_kw = model.load_profile_mw(inputs) * 1000
        units = int(np.ceil(load_kw.max() / config.kw_diesel_generator - 1e-9))
        tkm = (inputs.km_flight * config.co2_flight + inputs.km_truck * config.co2_truck
               + inputs.km_train * config.co2_train + inputs.km_ship * config.co2_ship) * 1e-6
        hand_tr = units * config.kg_diesel_generator / 1000 * tkm
        hand_op = load_kw.sum() * config.co2_emissions_diesel_generator * 1e-6
        plaus.append({'scenario': s, 'peak_kW': load_kw.max(), 'units_hand': units,
                      'units_tool': r.actual_diesel_units, 'energy_kWh': load_kw.sum(),
                      'transport_hand_t': hand_tr, 'transport_tool_t': r.actual_co2_transport_t,
                      'operation_hand_t': hand_op, 'operation_tool_t': r.actual_co2_operation_t,
                      'max_deviation_percent': 100 * max(abs(hand_tr - r.actual_co2_transport_t) / hand_tr,
                                                         abs(hand_op - r.actual_co2_operation_t) / hand_op)})
        renewable_share = 100 * (1 - r.new_diesel_energy_kwh / r.energy_demand_kwh)
        sc = config.SCENARIOS[s]
        values.update({
            f'S{s}_days': f'{model.period_days(inputs)}',
            f'S{s}_peak_kw': f'{r.peak_load_kw:.1f}',
            f'S{s}_energy_kwh': f'{r.energy_demand_kwh:,.0f}',
            f'S{s}_km_total': f"{sc['km_truck'] + sc['km_flight'] + sc['km_ship'] + sc['km_train']:,.0f}",
            f'S{s}_act_units': f'{r.actual_diesel_units}', f'S{s}_act_kw': f'{r.actual_diesel_kw:.1f}',
            f'S{s}_act_tr': f'{r.actual_co2_transport_t:.2f}', f'S{s}_act_op': f'{r.actual_co2_operation_t:.2f}',
            f'S{s}_act_tot': f'{r.actual_co2_total_t:.2f}',
            f'S{s}_new_diesel_units': f'{r.new_diesel_units}', f'S{s}_new_diesel_kw': f'{r.new_diesel_kw:.1f}',
            f'S{s}_new_pv_units': f'{r.new_pv_units}', f'S{s}_new_pv_kwp': f'{r.new_pv_kwp:.1f}',
            f'S{s}_new_wind_units': f'{r.new_wind_units}', f'S{s}_new_wind_kw': f'{r.new_wind_kw:.1f}',
            f'S{s}_new_batt_units': f'{r.new_battery_units}', f'S{s}_new_batt_kwh': f'{r.new_battery_kwh:.0f}',
            f'S{s}_new_tr': f'{r.new_co2_transport_t:.2f}', f'S{s}_new_op': f'{r.new_co2_operation_t:.2f}',
            f'S{s}_new_tot': f'{r.new_co2_total_t:.2f}',
            f'S{s}_red_tot_t': f'{r.reduction_total_t:.2f}', f'S{s}_red_tot_pct': f'{r.reduction_total_percent:.1f}',
            f'S{s}_tr_change_pct': f'{-r.reduction_transport_percent:.0f}',
            f'S{s}_red_op_pct': f'{r.reduction_operation_percent:.1f}',
            f'S{s}_res_share_pct': f'{renewable_share:.0f}',
            f'S{s}_max_charge_kw': f'{r.max_charging_power_per_module_kw:.1f}',
        })
    pd.DataFrame([dict(scenario=s, **base[s].as_dict()) for s in base]).to_csv(out('scenario_results.csv'), index=False)
    plaus = pd.DataFrame(plaus)
    plaus.to_csv(out('plausibility_check.csv'), index=False)
    dev = plaus['max_deviation_percent'].max()
    values['PLAUS_max_dev_pct'] = '<0.001' if dev < 0.001 else f'{dev:.3f}'

    # Table 5 of the article: scenario overview (inputs and results)
    table = pd.DataFrame({
        '': ['Location', 'Season, period of use', 'Transport (outward and return where applicable)',
             'Peak load / energy demand', 'Actual system: diesel units', 'Actual system: CO2 transport / operation / total',
             'New system: diesel units', 'New system: PV / wind / battery', 'New system: CO2 transport / operation / total',
             'Change of total CO2 emissions'],
        **{f'Scenario {s}': [
            ['Calvi, Corsica (FR)', 'Hlučín near Ostrava (CZ)', 'Chautara, Sindhupalchowk (NP)'][s - 1],
            f"{['Summer', 'Winter', 'Spring'][s - 1]}, {config.SCENARIOS[s]['start_date'][5:]} to "
            f"{config.SCENARIOS[s]['end_date'][5:]} ({values[f'S{s}_days']} d)",
            ', '.join(f'{k} {v:,.0f} km' for k, v in (('truck', config.SCENARIOS[s]['km_truck']),
                                                       ('ship', config.SCENARIOS[s]['km_ship']),
                                                       ('air', config.SCENARIOS[s]['km_flight']),
                                                       ('rail', config.SCENARIOS[s]['km_train'])) if v),
            f"{values[f'S{s}_peak_kw']} kW / {values[f'S{s}_energy_kwh']} kWh",
            f"{values[f'S{s}_act_units']} x {config.kw_diesel_generator} kW",
            f"{values[f'S{s}_act_tr']} / {values[f'S{s}_act_op']} / {values[f'S{s}_act_tot']} t",
            f"{values[f'S{s}_new_diesel_units']} x {config.kw_diesel_generator} kW",
            f"{values[f'S{s}_new_pv_kwp']} kWp / {values[f'S{s}_new_wind_kw']} kW / {values[f'S{s}_new_batt_kwh']} kWh",
            f"{values[f'S{s}_new_tr']} / {values[f'S{s}_new_op']} / {values[f'S{s}_new_tot']} t",
            f"-{values[f'S{s}_red_tot_t']} t ({-base[s].reduction_total_percent:.1f} %)",
        ] for s in (1, 2, 3)}})
    table.to_csv(out('table_scenarios.csv'), index=False)

    if not args.no_sensitivity:
        sens = []
        # (a) air transport distance, Scenario 3, and break-even distance
        inputs3 = model.Inputs.from_scenario(3)
        curve = []
        for km in AIR_DISTANCES:
            changed = copy.deepcopy(inputs3)
            changed.km_flight = km
            r = calc(changed, 3)[0]
            curve.append((km, r))
            sens.append(row('Air transport distance (km)', 3, km, r))
        low = max([km for km, r in curve if has_renewables(r)], default=None)
        high = min([km for km, r in curve if not has_renewables(r) and (low is None or km > low)], default=None)
        if low is not None and high is not None:
            while high - low > 50:
                mid = (low + high) / 2
                changed = copy.deepcopy(inputs3)
                changed.km_flight = mid
                if has_renewables(calc(changed, 3)[0]):
                    low = mid
                else:
                    high = mid
            values['BE_km'] = f'{50 * round((low + high) / 2 / 50):,.0f}'
        else:
            values['BE_km'] = 'not found in 0-6,800 km'
        pd.DataFrame([dict(km=km, **r.as_dict()) for km, r in curve]).to_csv(out('air_distance_scenario_3.csv'), index=False)
        values['AIR0_S3_red_pct'] = f'{curve[0][1].reduction_total_percent:.1f}'
        values['AIR0_S3_cell'] = cell(curve[0][1])

        base_z0 = config.roughness_factor
        for s in (1, 2, 3):
            inputs = model.Inputs.from_scenario(s)
            # (b) roughness length
            for z0 in ROUGHNESS:
                with override(roughness_factor=z0):
                    r = base[s] if z0 == base_z0 else calc(inputs, s)[0]
                sens.append(row('Roughness length z0 (m)', s, z0, r))
                values[f'Z0_{z0}_S{s}_wind_kw'] = f'{r.new_wind_kw:.1f}'
                values[f'Z0_{z0}_S{s}_red_pct'] = f'{r.reduction_total_percent:.1f}'
                values[f'Z0_{z0}_S{s}_cell'] = cell(r)
            # (c) peak load +20 %
            r = calc(with_peak_increase(inputs), s)[0]
            sens.append(row('Peak hour load +20 %', s, '+20 %', r))
            values[f'PEAK_S{s}_act_units'] = f'{r.actual_diesel_units}'
            values[f'PEAK_S{s}_new_diesel_units'] = f'{r.new_diesel_units}'
            values[f'PEAK_S{s}_red_pct'] = f'{r.reduction_total_percent:.1f}'
            values[f'PEAK_S{s}_cell'] = cell(r, units=True)
            values[f'BASE_S{s}_cell'] = cell(base[s], units=True)
            # (d) weather window: actual period instead of worst case
            r = calc(inputs, s, worst_case=False)[0]
            sens.append(row('Weather data of the actual period (no worst case)', s, '-', r))
            values[f'WIN_S{s}_red_pct'] = f'{r.reduction_total_percent:.1f}'
            values[f'WIN_S{s}_cell'] = cell(r)
            # (e) PV limit removed
            with override(maximum_power_pv_generator=float('inf')):
                r = calc(inputs, s)[0]
            sens.append(row('PV limit removed (60 kWp -> unlimited)', s, 'unlimited', r))
            values[f'PVINF_S{s}_pv_kwp'] = f'{r.new_pv_kwp:.0f}'
            values[f'PVINF_S{s}_red_pct'] = f'{r.reduction_total_percent:.1f}'
            values[f'PVINF_S{s}_cell'] = cell(r)
        sens = pd.DataFrame(sens)
        sens.to_csv(out('sensitivity_results.csv'), index=False)
        make_sensitivity_figure(curve, sens, base, values.get('BE_km'), out('fig_sensitivity.png'))

    with open(out('manuscript_values.json'), 'w', encoding='utf-8') as f:
        json.dump({'_version': __version__, **values}, f, indent=1, ensure_ascii=False)
    weather_files = []
    for s in (1, 2, 3):
        for path in cache_files(config.SCENARIOS[s]['latitude'], config.SCENARIOS[s]['longitude']):
            weather_files.append(f'  {os.path.basename(path)}\n    SHA-256 {sha256(path)}\n')
    with open(out('README.txt'), 'w', encoding='utf-8') as f:
        f.write(f'Results of OptiBase {__version__}\n'
                'scenario_results.csv        all results of Scenarios 1-3\n'
                'table_scenarios.csv         Table 5 of the article (scenario overview)\n'
                'plausibility_check.csv      hand calculation vs. tool output, actual system (Extended data)\n'
                'sensitivity_results.csv     one-at-a-time sensitivity analysis (Table 6)\n'
                'air_distance_scenario_3.csv air transport distance and break-even (Figure 11a)\n'
                'fig_sensitivity.png         Figure 11\n'
                'manuscript_values.json      values quoted in the text of the article\n'
                'timeseries_scenario_*.csv   hourly dispatch of the new system (local use only, see below)\n\n'
                'The result files are licensed under the Creative Commons Attribution 4.0 International\n'
                'licence (CC BY 4.0), except timeseries_scenario_*.csv: the hourly PV and wind output in\n'
                'these files is derived from renewables.ninja data (CC BY-NC 4.0), so they are subject to\n'
                'that licence and are not part of the published results.\n\n'
                f'Weather data used (renewables.ninja, MERRA-2, year {config.weather_year}, CC BY-NC 4.0, not\n'
                'included; downloaded again with a renewables.ninja token), files in weather_cache/:\n'
                + ''.join(weather_files))
    print(f'Results written to {os.path.abspath(args.out)}')


def make_sensitivity_figure(curve, sens, base, break_even, path):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    plt.rcParams.update({'font.family': 'sans-serif', 'font.sans-serif': ['Arial', 'DejaVu Sans']})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.4), gridspec_kw={'width_ratios': [1, 1.25]})
    km = [c[0] for c in curve]
    ax1.plot(km, [c[1].actual_co2_total_t for c in curve], marker='o', markersize=6, linewidth=2, color='#666666', label='Actual system (diesel only)')
    ax1.plot(km, [c[1].new_co2_total_t for c in curve], marker='s', markersize=6, linewidth=2, color='#257de0', label='New system (optimised)')
    try:
        be = float(str(break_even).replace(',', ''))
        ax1.axvline(be, color='#191919', linestyle='--', linewidth=1)
        ax1.annotate(f'break-even\n{break_even} km', xy=(be, ax1.get_ylim()[1] * 0.9), ha='right',
                     fontsize=8, color='#191919', xytext=(-4, 0), textcoords='offset points')
    except ValueError:
        pass
    ax1.set_xlabel('Air transport distance in Scenario 3 (km)')
    ax1.set_ylabel('Total CO$_2$e emissions (t)')
    ax1.set_title('(a) Air transport distance, Scenario 3', fontsize=10, loc='left')
    ax1.legend(fontsize=8, frameon=False)
    ax1.grid(alpha=0.3)

    cases = [('Base case', None),
             ('z0 = 0.03 m', ('Roughness length z0 (m)', 0.03)),
             ('z0 = 1.0 m', ('Roughness length z0 (m)', 1.0)),
             ('Peak hour +20 %', ('Peak hour load +20 %', '+20 %')),
             ('Actual-period weather', ('Weather data of the actual period (no worst case)', '-')),
             ('No PV limit', ('PV limit removed (60 kWp -> unlimited)', 'unlimited'))]
    colors = {1: '#257de0', 2: '#f47230', 3: '#00b894'}
    y = np.arange(len(cases))
    for i, s in enumerate((1, 2, 3)):
        xs = []
        for label, key in cases:
            if key is None:
                xs.append(base[s].reduction_total_percent)
            else:
                sel = sens[(sens.case == key[0]) & (sens.scenario == s) & (sens.value.astype(str) == str(key[1]))]
                xs.append(float(sel.reduction_percent.iloc[0]))
        ax2.scatter(xs, y + (i - 1) * 0.22, color=colors[s], label=f'Scenario {s}', s=64, zorder=3, edgecolor='white', linewidth=1)
    ax2.axvline(0, color='black', linewidth=0.8)
    ax2.set_yticks(y)
    ax2.set_yticklabels([c[0] for c in cases], fontsize=9)
    ax2.invert_yaxis()
    ax2.set_xlabel('Reduction of total CO$_2$e emissions, new vs. actual system (%)')
    ax2.set_title('(b) One-at-a-time variations', fontsize=10, loc='left')
    ax2.legend(fontsize=8, frameon=False, loc='center left', bbox_to_anchor=(1.01, 0.5))
    ax2.grid(axis='x', alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


if __name__ == '__main__':
    main()
