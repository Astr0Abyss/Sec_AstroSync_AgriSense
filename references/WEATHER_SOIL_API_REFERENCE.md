# Weather, Geocoding, and Soil API Reference

This cleans up the supplied API notes into implementation requirements.

## Open-Meteo forecast

```text
GET https://api.open-meteo.com/v1/forecast
```

Suggested variables:

- daily temperature max/min
- daily precipitation/rain sum
- hourly relative humidity
- hourly precipitation probability
- wind speed
- reference evapotranspiration where useful

Use `timezone=auto`. Store units and dates from the response.

## Nominatim geocoding

```text
GET https://nominatim.openstreetmap.org/search
```

Parameters:

```text
q=<location>
format=jsonv2
countrycodes=bd
limit=5
addressdetails=1
```

Requirements:

- identifying custom User-Agent
- cache results
- no autocomplete
- maximum one request per second on public service
- visible OpenStreetMap attribution

## SoilGrids optional enrichment

```text
GET https://rest.isric.org/soilgrids/v2.0/properties/query
```

The API is beta and may be unavailable. Respect fair use of approximately five calls per minute and cache coordinate results. Keep behind `SOILGRIDS_ENABLED=false` until Tier 0 is stable.
