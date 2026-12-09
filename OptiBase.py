# -*- coding: utf-8 -*-
"""
OptiBase v1.1 - Optimization tool for reducing emissions from energy self-sufficient
accommodation in international disaster response operations by implementing
photovoltaic generators, wind generators and battery storage systems.

Start the graphical user interface with:   python OptiBase.py
Reproduce all results of the article with:  python run_scenarios.py

Copyright (C) 2025-2026 Leon Himmelsbach

This program is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License as published by the Free Software Foundation,
either version 3 of the License, or (at your option) any later version.
This program is distributed in the hope that it will be useful, but WITHOUT ANY
WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS FOR A
PARTICULAR PURPOSE. See the GNU General Public License for more details.
You should have received a copy of the GNU General Public License along with this
program. If not, see <https://www.gnu.org/licenses/>.

Weather data: renewables.ninja (Stefan Pfenninger, Iain Staffell); see README.
"""
from optibase.gui import main

if __name__ == '__main__':
    main()
