# -*- coding: utf-8 -*-
"""
Graphical user interface of OptiBase (tkinter).

Layout as in v1.0: input mask on the left (coordinates, transport, load profile,
period of use), results on the right. New in v1.1: absolute emissions of the new
system, a status line and export of the results as CSV.

Copyright (C) 2025-2026 Leon Himmelsbach
Licensed under the GNU General Public License, version 3 or (at your option) any later
version (GPL-3.0-or-later, see LICENSE).
"""
import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import pandas as pd
from tkcalendar import Calendar

from . import config, model
from .weather import WeatherDataError

NUMBER_OF_LOADS = 10


class OptiBaseApp:
    def __init__(self, root):
        self.root = root
        self.last = None   # (inputs, results, n_actual, n_new) of the last calculation
        root.title('OptiBase v1.1 - Optimization of the BoO energy system')
        root.geometry(f'{root.winfo_screenwidth()}x{root.winfo_screenheight()}')
        self._build_scroll_area()
        self._build_header()
        self._build_inputs()
        self._build_results()

    # ------------------------------------------------------------------ layout
    def _build_scroll_area(self):
        canvas = tk.Canvas(self.root)
        canvas.grid(row=0, column=0, sticky='nsew')
        sy = tk.Scrollbar(self.root, orient='vertical', command=canvas.yview)
        sy.grid(row=0, column=1, sticky='ns')
        sx = tk.Scrollbar(self.root, orient='horizontal', command=canvas.xview)
        sx.grid(row=1, column=0, sticky='ew')
        canvas.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
        self.frame = tk.Frame(canvas)
        canvas.create_window((0, 0), window=self.frame, anchor='nw')
        self.frame.bind('<Configure>', lambda e: canvas.configure(scrollregion=canvas.bbox('all')))
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(0, weight=1)

    def _build_header(self):
        head = tk.Frame(self.frame, padx=2.5)
        head.grid(row=0, column=0, sticky='w')
        tk.Label(head, text='Input:', font=('Arial', 12, 'bold')).grid(row=0, column=0, padx=5, sticky='w')
        self.scenario = tk.IntVar(value=0)
        for col, (text, value) in enumerate([('custom', 0), ('Scenario 1', 1), ('Scenario 2', 2), ('Scenario 3', 3)], 1):
            tk.Radiobutton(head, text=text, variable=self.scenario, value=value,
                           command=self.apply_scenario).grid(row=0, column=col, padx=5, pady=5, sticky='w')
        tk.Button(head, text='Start Calculation', command=self.calculate).grid(row=0, column=5, padx=5)
        tk.Button(head, text='Save results (CSV)', command=self.save_results).grid(row=0, column=6, padx=5)
        tk.Button(head, text='Close', command=self.root.destroy).grid(row=0, column=7, padx=5)
        self.status = tk.Label(head, text='Ready.', fg='gray')
        self.status.grid(row=0, column=8, padx=10, sticky='w')

    def _entry(self, parent, row, col, padx, width=10):
        var = tk.StringVar()
        tk.Entry(parent, textvariable=var, width=width).grid(row=row, column=col, pady=5, padx=padx, sticky='w')
        return var

    def _build_inputs(self):
        f = tk.Frame(self.frame, borderwidth=2, relief='solid', padx=2.5, pady=2.5)
        f.grid(row=1, column=0, pady=5, padx=5)
        bold = ('Arial', 12, 'bold')
        # coordinates
        tk.Label(f, text='Coordinates:', font=bold).grid(row=0, column=0, sticky='w', pady=5)
        self.lat = self._entry(f, 0, 1, (5, 2))
        tk.Label(f, text='° Latitude').grid(row=0, column=1, padx=(75, 0), sticky='w')
        self.lon = self._entry(f, 1, 1, (5, 2))
        tk.Label(f, text='° Longitude').grid(row=1, column=1, padx=(75, 0), sticky='w')
        self.utc = self._entry(f, 2, 1, (5, 2))
        tk.Label(f, text='h UTC offset (local time)').grid(row=2, column=1, padx=(75, 0), sticky='w')
        # transport
        tk.Label(f, text='Transport:', font=bold).grid(row=0, column=2, sticky='w', pady=5)
        self.truck = self._entry(f, 0, 2, (100, 2))
        tk.Label(f, text='km by truck').grid(row=0, column=2, padx=(150, 0), sticky='w')
        self.flight = self._entry(f, 1, 2, (100, 2))
        tk.Label(f, text='km by airplane').grid(row=1, column=2, padx=(150, 0), sticky='w')
        self.ship = self._entry(f, 0, 2, (250, 5))
        tk.Label(f, text='km by ship').grid(row=0, column=2, padx=(300, 5), sticky='w')
        self.train = self._entry(f, 1, 2, (250, 5))
        tk.Label(f, text='km by train').grid(row=1, column=2, padx=(300, 5), sticky='w')
        # load profile
        tk.Label(f, text='Load profile:', font=bold).grid(row=4, column=0, sticky='w', pady=5)
        tk.Label(f, text='name:').grid(row=4, column=1, sticky='w', pady=5)
        tk.Label(f, text='power (kW):').grid(row=4, column=1, sticky='e', pady=5, padx=(2, 5))
        tk.Label(f, text='time of use (local time):').grid(row=4, column=2, sticky='w', pady=5)
        style = ttk.Style()
        style.configure('Inactive.TButton', font=('Arial', 9), padding=[0, 0], width=2, borderwidth=1,
                        relief='solid', background='lightgray', foreground='gray')
        style.configure('Active.TButton', font=('Arial', 9), padding=[0, 0], width=2, borderwidth=2,
                        relief='solid', background='green', foreground='green')
        self.load_names, self.load_powers, self.hour_states, self.hour_buttons = [], [], [], []
        for i in range(NUMBER_OF_LOADS):
            name = tk.StringVar(value=f'load{i + 1}')
            tk.Entry(f, textvariable=name, width=15).grid(row=5 + i, column=1, pady=5, padx=(5, 75), sticky='w')
            power = tk.StringVar(value='0.00')
            tk.Entry(f, textvariable=power, width=5).grid(row=5 + i, column=1, pady=5, padx=(2, 10), sticky='e')
            hours = tk.Frame(f, bg='white')
            hours.grid(row=5 + i, column=2, padx=5, pady=5)
            states, buttons = [], []
            for hour in range(24):
                state = tk.IntVar(value=0)
                btn = ttk.Button(hours, text=f'{hour:02d}', style='Inactive.TButton',
                                 command=lambda h=hour, l=i: self.toggle_hour(l, h))
                btn.grid(row=0, column=hour, sticky='nsew')
                states.append(state)
                buttons.append(btn)
            self.load_names.append(name)
            self.load_powers.append(power)
            self.hour_states.append(states)
            self.hour_buttons.append(buttons)
        # period of use
        tk.Label(f, text='Period of use:', font=bold).grid(row=26, column=0, sticky='nw', pady=5)
        self.label_start = tk.Label(f, text='Start date:')
        self.label_start.grid(row=26, column=2, padx=10, pady=5, sticky='w')
        self.start_calendar = Calendar(f, date_pattern='yyyy-mm-dd', showweeknumbers=False)
        self.start_calendar.grid(row=27, column=2, padx=10, pady=10, sticky='w')
        self.label_end = tk.Label(f, text='End date:')
        self.label_end.grid(row=26, column=2, padx=(270, 5), pady=5, sticky='w')
        self.end_calendar = Calendar(f, date_pattern='yyyy-mm-dd', showweeknumbers=False)
        self.end_calendar.grid(row=27, column=2, padx=(270, 10), pady=10, sticky='w')
        self.start_calendar.bind('<<CalendarSelected>>', self.update_period_labels)
        self.end_calendar.bind('<<CalendarSelected>>', self.update_period_labels)

    def _build_results(self):
        tk.Label(self.frame, text='Results:', font=('Arial', 12, 'bold')).grid(row=0, column=3, columnspan=4)
        r = tk.Frame(self.frame, borderwidth=2, relief='solid', padx=2.5, pady=2.5)
        r.grid(row=1, column=3, pady=5, padx=5, sticky='n')
        self.out = {}
        rows = [
            ('h', 'Actual system:'),
            ('actual_diesel', 'Power of diesel generator:'),
            ('actual_total', 'CO2 emissions (total):'),
            ('actual_transport', 'CO2 emissions (transport):'),
            ('actual_operation', 'CO2 emissions (operation):'),
            ('h', 'Optimized system:'),
            ('new_diesel', 'Power of diesel generator:'),
            ('new_pv', 'Power of PV generator:'),
            ('new_wind', 'Power of wind generator:'),
            ('new_battery', 'Capacity of battery storage:'),
            ('new_total', 'CO2 emissions (total):'),
            ('new_transport', 'CO2 emissions (transport):'),
            ('new_operation', 'CO2 emissions (operation):'),
            ('h', 'Change compared with the actual system:'),
            ('red_total', 'CO2 reduction (total):'),
            ('red_transport', 'CO2 reduction (transport):'),
            ('red_operation', 'CO2 reduction (operation):'),
        ]
        for row, (key, text) in enumerate(rows, 1):
            if key == 'h':
                tk.Label(r, text=text, font=('Arial', 12, 'bold')).grid(row=row, column=0, columnspan=2, pady=5, sticky='w')
                continue
            tk.Label(r, text=text).grid(row=row, column=0, sticky='w')
            self.out[key] = tk.Label(r, text='-')
            self.out[key].grid(row=row, column=1, sticky='e', padx=(10, 0))

    # ----------------------------------------------------------------- actions
    def toggle_hour(self, load, hour):
        state = self.hour_states[load][hour]
        state.set(0 if state.get() else 1)
        self.hour_buttons[load][hour].config(style='Active.TButton' if state.get() else 'Inactive.TButton')

    def update_period_labels(self, event=None):
        start, end = self.start_calendar.get_date(), self.end_calendar.get_date()
        if start > end:
            self.label_start.config(text='Start date must be before the end date!', fg='red')
            self.label_end.config(text='')
            return
        self.label_start.config(text=f'Start date: {start[8:10]}.{start[5:7]}.', fg='black')
        self.label_end.config(text=f'End date: {end[8:10]}.{end[5:7]}.', fg='black')

    def apply_scenario(self):
        number = self.scenario.get()
        for v in (self.lat, self.lon, self.utc, self.truck, self.flight, self.ship, self.train):
            v.set('')
        for i in range(NUMBER_OF_LOADS):
            self.load_names[i].set(f'load{i + 1}')
            self.load_powers[i].set('0.00')
            for hour in range(24):
                self.hour_states[i][hour].set(0)
                self.hour_buttons[i][hour].config(style='Inactive.TButton')
        if number == 0:
            return
        s = config.SCENARIOS[number]
        self.lat.set(str(s['latitude']))
        self.lon.set(str(s['longitude']))
        self.utc.set('' if s.get('utc_offset_hours') is None else str(s['utc_offset_hours']))
        self.truck.set(str(s['km_truck']))
        self.flight.set(str(s['km_flight']))
        self.ship.set(str(s['km_ship']))
        self.train.set(str(s['km_train']))
        for i, (name, power, hours) in enumerate(s['loads'][:NUMBER_OF_LOADS]):
            self.load_names[i].set(name)
            self.load_powers[i].set(str(power))
            for hour in hours:
                self.hour_states[i][hour].set(1)
                self.hour_buttons[i][hour].config(style='Active.TButton')
        self.start_calendar.selection_set(s['start_date'])
        self.end_calendar.selection_set(s['end_date'])
        self.update_period_labels()

    def read_inputs(self):
        def number(var, label):
            try:
                return float(var.get().replace(',', '.'))
            except ValueError:
                raise model.InputError(f'Please enter a number for "{label}".')
        loads = []
        for i in range(NUMBER_OF_LOADS):
            hours = [h for h in range(24) if self.hour_states[i][h].get()]
            loads.append((self.load_names[i].get(), number(self.load_powers[i], f'power of load {i + 1}'), hours))
        return model.Inputs(
            latitude=number(self.lat, 'latitude'), longitude=number(self.lon, 'longitude'),
            km_truck=number(self.truck, 'km by truck'), km_flight=number(self.flight, 'km by airplane'),
            km_ship=number(self.ship, 'km by ship'), km_train=number(self.train, 'km by train'),
            start_date=self.start_calendar.get_date(), end_date=self.end_calendar.get_date(), loads=loads,
            utc_offset_hours=number(self.utc, 'UTC offset') if self.utc.get().strip() else None)

    def calculate(self):
        try:
            inputs = self.read_inputs()
            inputs.check()
        except model.InputError as error:
            messagebox.showerror('Input error', str(error))
            return
        self.status.config(text='Calculating ...', fg='blue')
        self.root.update_idletasks()
        try:
            results, n_actual, n_new = model.run(inputs)
        except WeatherDataError as error:
            self.status.config(text='Calculation stopped: no weather data.', fg='red')
            messagebox.showerror('Weather data', str(error))
            return
        except Exception as error:   # solver or unexpected errors
            self.status.config(text='Calculation stopped.', fg='red')
            messagebox.showerror('Error', str(error))
            return
        self.last = (inputs, results, n_actual, n_new)
        self.show(results)
        self.status.config(text='Calculation finished.', fg='green')

    def show(self, r):
        d, pv, w, b = (config.kw_diesel_generator, config.kWp_pv_generator,
                       config.kW_wind_generator, config.kWh_battery)
        self.out['actual_diesel'].config(text=f'({r.actual_diesel_units} x {d} kW) -> {r.actual_diesel_kw:.1f} kW')
        self.out['actual_total'].config(text=f'{r.actual_co2_total_t:.2f} t')
        self.out['actual_transport'].config(text=f'{r.actual_co2_transport_t:.2f} t')
        self.out['actual_operation'].config(text=f'{r.actual_co2_operation_t:.2f} t')
        self.out['new_diesel'].config(text=f'({r.new_diesel_units} x {d} kW) -> {r.new_diesel_kw:.1f} kW')
        self.out['new_pv'].config(text=f'({r.new_pv_units} x {pv} kWp) -> {r.new_pv_kwp:.1f} kWp')
        self.out['new_wind'].config(text=f'({r.new_wind_units} x {w} kW) -> {r.new_wind_kw:.1f} kW')
        self.out['new_battery'].config(text=f'({r.new_battery_units} x {b} kWh) -> {r.new_battery_kwh:.0f} kWh')
        self.out['new_total'].config(text=f'{r.new_co2_total_t:.2f} t')
        self.out['new_transport'].config(text=f'{r.new_co2_transport_t:.2f} t')
        self.out['new_operation'].config(text=f'{r.new_co2_operation_t:.2f} t')
        self.out['red_total'].config(text=f'{r.reduction_total_t:.2f} t -> {r.reduction_total_percent:.2f} %')
        self.out['red_transport'].config(text=f'{r.reduction_transport_t:.2f} t -> {r.reduction_transport_percent:.2f} %')
        self.out['red_operation'].config(text=f'{r.reduction_operation_t:.2f} t -> {r.reduction_operation_percent:.2f} %')

    def save_results(self):
        if self.last is None:
            messagebox.showinfo('Save results', 'Please run a calculation first.')
            return
        path = filedialog.asksaveasfilename(defaultextension='.csv', filetypes=[('CSV', '*.csv')],
                                            initialfile='optibase_results.csv')
        if not path:
            return
        inputs, results, n_actual, n_new = self.last
        root, ext = os.path.splitext(path)
        path_series = root + '_timeseries' + (ext or '.csv')
        series = pd.concat([model.load_profile_mw(inputs).rename('load_MW'),
                            n_new.generators_t.p.add_suffix('_MW'),
                            n_new.storage_units_t.p.add_suffix('_MW'),
                            n_new.storage_units_t.state_of_charge.add_suffix('_SOC_MWh')], axis=1)
        try:
            pd.Series(results.as_dict()).to_csv(path, header=['value'])
            series.to_csv(path_series, index_label='time')
        except OSError as error:
            messagebox.showerror('Save results', f'The results could not be saved:\n{error}\n\n'
                                 'Is the file open in another program?')
            return
        self.status.config(text=f'Results saved: {path} and {os.path.basename(path_series)}', fg='green')


def main():
    root = tk.Tk()
    OptiBaseApp(root)
    root.mainloop()


if __name__ == '__main__':
    main()
