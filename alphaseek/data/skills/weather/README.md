# Weather Skill

Fetch current weather information and forecasts for locations worldwide using the Open-Meteo API.

## ✅ No API Key Required!

This skill uses **Open-Meteo**, a free and open-source weather API. No registration, no API key, no setup needed!

Just ask about the weather and it works.

## What This Skill Does

- ☀️ Get current weather for any location
- 📅 Fetch up to 16-day weather forecasts
- 🌡️ Support multiple temperature units (Celsius, Fahrenheit)
- 🗺️ Query by city name (automatically geocoded to coordinates)
- ⚡ Fast, reliable, and completely free

## Example Usage

The weather skill is integrated into Alphaseek and can be invoked through natural language commands:

```
"What's the weather in London?"
"Get the forecast for Tokyo, Japan"
"Show me the weather in New York in Fahrenheit"
"What's the 5-day forecast for Paris?"
"Will it rain in Seattle tomorrow?"
```

The skill automatically:
1. Converts city names to coordinates using the Geocoding API
2. Fetches weather data from Open-Meteo
3. Formats the response in a readable way with emojis

## Documentation

- `SKILL.md` - Complete skill documentation for AI agents and implementation details
- `README.md` - This file (quick reference for users)

## Supported Features

### Current Weather
- Temperature and "feels like" temperature
- Humidity and cloud cover
- Wind speed and direction
- Weather conditions (clear, cloudy, rain, snow, etc.)
- Precipitation amount

### Forecasts
- Up to 16 days ahead
- Daily high/low temperatures
- Precipitation probability and amount
- Sunrise/sunset times
- UV index
- Wind conditions

## Supported Locations

- **City name:** `"London"`, `"Tokyo"`, `"New York"`
- **City + Country:** `"Paris, France"`, `"Sydney, Australia"`
- **Coordinates:** Latitude and longitude (handled internally)

## API Information

**Open-Meteo API:**
- **Free:** No API key required
- **Open Source:** https://github.com/open-meteo/open-meteo
- **Rate Limits:** 10,000 requests/day for non-commercial use
- **Data Sources:** Multiple national weather services worldwide

## Troubleshooting

### City Not Found?

- Try adding the country name: "Paris, France" instead of "Paris"
- Check spelling
- For less common locations, try a nearby major city

### Getting Wrong Location?

- Be more specific: "London, UK" vs "London, Ontario"
- The API returns the most relevant match by default

## Resources

- **Open-Meteo Website:** https://open-meteo.com/
- **API Documentation:** https://open-meteo.com/en/docs
- **Geocoding API:** https://open-meteo.com/en/docs/geocoding-api
- **GitHub:** https://github.com/open-meteo/open-meteo

## Version

3.0.0 (2026-02-07)

### Changelog

- **3.0.0** - Switched to Open-Meteo API (no API key required!)
- **2.x** - OpenWeather API with API key requirement
- **1.0.0** - Initial release
