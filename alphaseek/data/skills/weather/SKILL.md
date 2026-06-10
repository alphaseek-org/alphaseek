---
name: weather
version: 3.0.0
description: Fetch current weather information and forecasts for locations worldwide using Open-Meteo API. No API key required. Use when users ask about weather conditions, temperature, forecasts, or climate data.
author: Alphaseek Team
license: MIT
tags: [weather, api, data, information]
dependencies: []
required_functions: ["http_get"]
compatibility:
  alphaseek: ">=0.1.0"
---

# Weather Skill

**Type:** HTTP API Skill  
**Purpose:** Fetch current weather information and forecasts using Open-Meteo API (free, no API key required)

## Overview

This skill provides access to the Open-Meteo API for fetching current weather conditions and forecasts. **No API key is required** - the API is free and open.

**Key Use Cases:**
- Answering "What's the weather in [city]?" questions
- Providing weather forecasts for trip planning
- Comparing weather across multiple locations
- Getting current temperature and conditions

## Prerequisites

### ✅ No API Key Required!

Open-Meteo is a free, open-source weather API. No registration or API key needed.

**Note:** Open-Meteo requires coordinates (latitude/longitude). If the user provides a city name, you'll need to:
1. Use the Geocoding API to convert city name to coordinates
2. Then fetch weather for those coordinates

## How to Use This Skill

1. If user provides a city name, first convert it to coordinates using the Geocoding API
2. Make an HTTP GET request to the Open-Meteo forecast endpoint with coordinates
3. Parse and format the JSON response for the user

## API Schema

### Geocoding API (City Name to Coordinates)

**Base URL:**
```
https://geocoding-api.open-meteo.com/v1/search
```

**Endpoint:** `GET /search`

**Query Parameters:**
```json
{
  "name": "city name (e.g., 'London', 'Tokyo', 'New York')",
  "count": "number of results (default: 1, max: 100)",
  "language": "language code (e.g., 'en', 'de', 'fr')",
  "format": "json (default)"
}
```

**Example Request:**
```
GET https://geocoding-api.open-meteo.com/v1/search?name=London&count=1
```

**Response Schema:**
```json
{
  "results": [
    {
      "id": 2643743,
      "name": "London",
      "latitude": 51.50853,
      "longitude": -0.12574,
      "elevation": 25.0,
      "country": "United Kingdom",
      "country_code": "GB",
      "admin1": "England",
      "timezone": "Europe/London"
    }
  ]
}
```

### Weather Forecast API

**Base URL:**
```
https://api.open-meteo.com/v1/forecast
```

**Endpoint:** `GET /forecast`

**Query Parameters:**
```json
{
  "latitude": "latitude coordinate (required)",
  "longitude": "longitude coordinate (required)",
  "current": "comma-separated list of current weather variables",
  "hourly": "comma-separated list of hourly forecast variables",
  "daily": "comma-separated list of daily forecast variables",
  "temperature_unit": "celsius (default) | fahrenheit",
  "wind_speed_unit": "kmh (default) | ms | mph | kn",
  "precipitation_unit": "mm (default) | inch",
  "timezone": "timezone (e.g., 'auto', 'Europe/London', 'America/New_York')",
  "forecast_days": "number of forecast days (1-16, default: 7)"
}
```

### Current Weather Variables

Use `current=` parameter with these values:
- `temperature_2m` - Current temperature
- `relative_humidity_2m` - Relative humidity
- `apparent_temperature` - Feels-like temperature
- `is_day` - Day/night indicator
- `precipitation` - Current precipitation
- `rain` - Current rain
- `showers` - Current showers
- `snowfall` - Current snowfall
- `weather_code` - WMO weather code
- `cloud_cover` - Cloud cover percentage
- `pressure_msl` - Sea level pressure
- `surface_pressure` - Surface pressure
- `wind_speed_10m` - Wind speed at 10m
- `wind_direction_10m` - Wind direction at 10m
- `wind_gusts_10m` - Wind gusts at 10m

### Daily Weather Variables

Use `daily=` parameter with these values:
- `weather_code` - Daily weather code
- `temperature_2m_max` - Maximum temperature
- `temperature_2m_min` - Minimum temperature
- `apparent_temperature_max` - Max feels-like
- `apparent_temperature_min` - Min feels-like
- `sunrise` - Sunrise time
- `sunset` - Sunset time
- `daylight_duration` - Daylight duration in seconds
- `sunshine_duration` - Sunshine duration in seconds
- `uv_index_max` - Maximum UV index
- `precipitation_sum` - Total precipitation
- `rain_sum` - Total rain
- `showers_sum` - Total showers
- `snowfall_sum` - Total snowfall
- `precipitation_hours` - Hours with precipitation
- `precipitation_probability_max` - Max precipitation probability
- `wind_speed_10m_max` - Maximum wind speed
- `wind_gusts_10m_max` - Maximum wind gusts
- `wind_direction_10m_dominant` - Dominant wind direction

### Example: Current Weather Request

```
GET https://api.open-meteo.com/v1/forecast?latitude=51.5085&longitude=-0.1257&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m,wind_direction_10m&timezone=auto
```

**Response Schema:**
```json
{
  "latitude": 51.5,
  "longitude": -0.120000124,
  "generationtime_ms": 0.049948692321777344,
  "utc_offset_seconds": 0,
  "timezone": "Europe/London",
  "timezone_abbreviation": "GMT",
  "elevation": 23.0,
  "current_units": {
    "time": "iso8601",
    "interval": "seconds",
    "temperature_2m": "°C",
    "relative_humidity_2m": "%",
    "apparent_temperature": "°C",
    "weather_code": "wmo code",
    "wind_speed_10m": "km/h",
    "wind_direction_10m": "°"
  },
  "current": {
    "time": "2026-02-07T00:30",
    "interval": 900,
    "temperature_2m": 8.2,
    "relative_humidity_2m": 85,
    "apparent_temperature": 5.1,
    "weather_code": 3,
    "wind_speed_10m": 15.5,
    "wind_direction_10m": 230
  }
}
```

### Example: Daily Forecast Request

```
GET https://api.open-meteo.com/v1/forecast?latitude=35.6762&longitude=139.6503&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum,wind_speed_10m_max&timezone=auto&forecast_days=5
```

**Response Schema:**
```json
{
  "latitude": 35.6875,
  "longitude": 139.625,
  "timezone": "Asia/Tokyo",
  "daily_units": {
    "time": "iso8601",
    "weather_code": "wmo code",
    "temperature_2m_max": "°C",
    "temperature_2m_min": "°C",
    "precipitation_sum": "mm",
    "wind_speed_10m_max": "km/h"
  },
  "daily": {
    "time": ["2026-02-07", "2026-02-08", "2026-02-09", "2026-02-10", "2026-02-11"],
    "weather_code": [1, 3, 61, 3, 0],
    "temperature_2m_max": [12.5, 11.8, 10.2, 13.1, 14.5],
    "temperature_2m_min": [4.2, 5.1, 6.8, 3.9, 4.5],
    "precipitation_sum": [0.0, 0.0, 5.2, 0.1, 0.0],
    "wind_speed_10m_max": [18.5, 22.1, 28.4, 15.2, 12.8]
  }
}
```

## WMO Weather Codes

| Code | Description                   |
| ---- | ----------------------------- |
| 0    | Clear sky                     |
| 1    | Mainly clear                  |
| 2    | Partly cloudy                 |
| 3    | Overcast                      |
| 45   | Foggy                         |
| 48   | Depositing rime fog           |
| 51   | Light drizzle                 |
| 53   | Moderate drizzle              |
| 55   | Dense drizzle                 |
| 56   | Light freezing drizzle        |
| 57   | Dense freezing drizzle        |
| 61   | Slight rain                   |
| 63   | Moderate rain                 |
| 65   | Heavy rain                    |
| 66   | Light freezing rain           |
| 67   | Heavy freezing rain           |
| 71   | Slight snow                   |
| 73   | Moderate snow                 |
| 75   | Heavy snow                    |
| 77   | Snow grains                   |
| 80   | Slight rain showers           |
| 81   | Moderate rain showers         |
| 82   | Violent rain showers          |
| 85   | Slight snow showers           |
| 86   | Heavy snow showers            |
| 95   | Thunderstorm                  |
| 96   | Thunderstorm with slight hail |
| 99   | Thunderstorm with heavy hail  |

## Temperature Units

- **`celsius`**: Celsius (default)
- **`fahrenheit`**: Fahrenheit

Use `temperature_unit=fahrenheit` to get temperatures in Fahrenheit.

## Usage Instructions for AI Model

### When to Use This Skill

Use this skill when the user asks about:
- Current weather in a location
- Weather forecasts
- Temperature information
- Weather conditions
- UV index
- Sunrise/sunset times

### Workflow

**Example: "What's the weather in London?"**

1. **Step 1: Get coordinates for London**
   ```
   GET https://geocoding-api.open-meteo.com/v1/search?name=London&count=1
   ```
   Extract: `latitude: 51.50853`, `longitude: -0.12574`

2. **Step 2: Get current weather**
   ```
   GET https://api.open-meteo.com/v1/forecast?latitude=51.50853&longitude=-0.12574&current=temperature_2m,relative_humidity_2m,apparent_temperature,weather_code,wind_speed_10m&timezone=auto
   ```

3. **Step 3: Present the information**
   - Temperature: `current.temperature_2m` with unit from `current_units.temperature_2m`
   - Conditions: Map `current.weather_code` to description using WMO codes table
   - Humidity: `current.relative_humidity_2m`
   - Wind: `current.wind_speed_10m`

**Example: "What's the 5-day forecast for Tokyo?"**

1. **Step 1: Get coordinates for Tokyo**
   ```
   GET https://geocoding-api.open-meteo.com/v1/search?name=Tokyo&count=1
   ```

2. **Step 2: Get daily forecast**
   ```
   GET https://api.open-meteo.com/v1/forecast?latitude=35.6762&longitude=139.6503&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=auto&forecast_days=5
   ```

3. **Step 3: Present as a formatted forecast**
   - Loop through `daily.time` array
   - Show date, high/low temps, conditions, precipitation

### Error Handling

**Common HTTP Status Codes:**
- `400`: Bad request - check parameters (e.g., invalid coordinates)
- `404`: Geocoding found no results - try alternative city name or spelling

**Geocoding Errors:**
- If `results` is empty or missing, the city was not found
- Suggest the user check spelling or provide more specifics (e.g., "Paris, France" vs "Paris, Texas")

### Formatting Tips

- Use emojis for better readability: 🌡️ ☁️ 💧 💨 ☀️ 🌧️ ❄️
- Include city name and country
- Show temperature with appropriate unit symbol (°C or °F)
- Convert weather codes to human-readable descriptions
- Format times using the user's timezone

### Weather Code to Emoji Mapping

| Code Range | Emoji | Meaning       |
| ---------- | ----- | ------------- |
| 0          | ☀️     | Clear         |
| 1-3        | ⛅     | Partly cloudy |
| 45-48      | 🌫️     | Fog           |
| 51-57      | 🌧️     | Drizzle       |
| 61-67      | 🌧️     | Rain          |
| 71-77      | ❄️     | Snow          |
| 80-82      | 🌦️     | Rain showers  |
| 85-86      | 🌨️     | Snow showers  |
| 95-99      | ⛈️     | Thunderstorm  |

## Reference

- **Open-Meteo API:** https://open-meteo.com/
- **API Documentation:** https://open-meteo.com/en/docs
- **Geocoding API:** https://open-meteo.com/en/docs/geocoding-api
- **GitHub:** https://github.com/open-meteo/open-meteo

## Version History

### 3.0.0 (2026-02-07)
- **Breaking Change:** Switched from OpenWeather to Open-Meteo API
- No API key required - completely free and open
- Added Geocoding API for city name to coordinates conversion
- Updated response schemas and examples
- Added WMO weather code reference table
- Added weather code to emoji mapping

### 2.2.0 (2026-02-03)
- Removed function-specific details to avoid redundancy with system prompt
- Focused documentation on API schema, endpoints, and response formats

### 2.1.0 (2026-02-02)
- Added `get_env` function usage for API key retrieval
- Updated usage instructions to highlight required functions

### 2.0.0 (2026-02-02)
- Converted to HTTP function-based skill
- Removed Python implementation code
- Added JSON schema for API endpoints

### 1.0.0 (2026-02-01)
- Initial release with OpenWeather API
