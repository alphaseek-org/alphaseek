# Weather data

Use Open-Meteo for current conditions and forecasts. It is free and requires no API key.

## Procedure

1. Percent-encode the entire user-supplied place as one `name` query-parameter value; do not concatenate raw place text into a URL. Request `https://geocoding-api.open-meteo.com/v1/search?name=<encoded-place>&count=5` and choose the result matching the requested country or region. Ask for disambiguation only when plausible results would materially change the answer.
2. Report the selected place name, country, first-level administrative region, latitude, and longitude so the resolution can be checked.
3. Request `https://api.open-meteo.com/v1/forecast` with the selected coordinates, `timezone=auto`, and only the current, hourly, or daily variables needed.
4. Preserve the API-provided units and local timestamps. Map WMO weather codes to human-readable conditions.
5. State the resolved place, forecast issuance/retrieval time, timezone, units, and forecast horizon.
6. For industry research, use weather only when it materially affects energy demand, grid stability, cooling, transport, agriculture, construction, or operations. Do not confuse a short forecast with climate evidence.

## Useful variables

- Current: `temperature_2m`, `relative_humidity_2m`, `apparent_temperature`, `is_day`, `precipitation`, `rain`, `showers`, `snowfall`, `weather_code`, `cloud_cover`, `pressure_msl`, `surface_pressure`, `wind_speed_10m`, `wind_direction_10m`, and `wind_gusts_10m`.
- Daily: `weather_code`, temperature and apparent-temperature minima/maxima, `sunrise`, `sunset`, daylight/sunshine duration, `uv_index_max`, precipitation probability/hours/totals, separate rain/showers/snowfall totals, maximum wind/gust speed, and dominant wind direction.
- Use `temperature_unit=celsius|fahrenheit`, `wind_speed_unit=kmh|ms|mph|kn`, and `precipitation_unit=mm|inch` according to the user's preference; otherwise preserve the API defaults. Forecasts support up to 16 days.

## WMO codes

| Codes | Meaning |
| --- | --- |
| 0 | Clear sky |
| 1–3 | Mainly clear to overcast |
| 45, 48 | Fog |
| 51–57 | Drizzle/freezing drizzle |
| 61–67 | Rain/freezing rain |
| 71–77 | Snow |
| 80–82 | Rain showers |
| 85, 86 | Snow showers |
| 95–99 | Thunderstorms, possibly with hail |

If geocoding finds no result, retry with a country or administrative region. If an API request fails, report the failure without inventing conditions.

Sources: [Open-Meteo forecast API](https://open-meteo.com/en/docs) and [geocoding API](https://open-meteo.com/en/docs/geocoding-api).
