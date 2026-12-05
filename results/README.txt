Results of OptiBase 1.1.0
scenario_results.csv        all results of Scenarios 1-3
table_scenarios.csv         Table 5 of the article (scenario overview)
plausibility_check.csv      hand calculation vs. tool output, actual system (Extended data)
sensitivity_results.csv     one-at-a-time sensitivity analysis (Table 6)
air_distance_scenario_3.csv air transport distance and break-even (Figure 11a)
fig_sensitivity.png         Figure 11
manuscript_values.json      values quoted in the text of the article
timeseries_scenario_*.csv   hourly dispatch of the new system (local use only, see below)

The result files are licensed under the Creative Commons Attribution 4.0 International
licence (CC BY 4.0), except timeseries_scenario_*.csv: the hourly PV and wind output in
these files is derived from renewables.ninja data (CC BY-NC 4.0), so they are subject to
that licence and are not part of the published results.

Weather data used (renewables.ninja, MERRA-2, year 2019, CC BY-NC 4.0, not
included; downloaded again with a renewables.ninja token), files in weather_cache/:
  pv_42.5672_8.7569_2019_merra2_tilt35_azim180_loss0.1.csv
    SHA-256 a1cb6b7b955a9e146e7c749766acc694e80bffa0f1b3b646334b8336f5cbf879
  wind_42.5672_8.7569_2019_h10.csv
    SHA-256 f0cfafb78f05c8da5b80ba816b24e8a15b5d5f86026b9c8f984263a3e6886533
  pv_49.8965_18.1974_2019_merra2_tilt35_azim180_loss0.1.csv
    SHA-256 bb661c7eb302938728ed42ff9a5e39e87f33695624aa18d0f206e867fc0c1702
  wind_49.8965_18.1974_2019_h10.csv
    SHA-256 4edf7bb207a1b2fc41750afeab8eb11f911c46800a5a5b93f2feb2534fb9fc71
  pv_27.7766_85.6958_2019_merra2_tilt35_azim180_loss0.1.csv
    SHA-256 ab6e2772a189219d7b090fee6358d2b864b04b18a2a97213002e83f50a7664e5
  wind_27.7766_85.6958_2019_h10.csv
    SHA-256 e445fd29da18dc53ee9099c4be73ca6fc1c89fc2d7b60b189f2c7a28c2c436da
