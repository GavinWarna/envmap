# EnvMap — Interactive Environmental Trends Explorer (Streamlit)

An end-to-end, no-API-key web app that visualizes global environmental trends over time—plus point tools for air quality and solar/temperature.

## Features
- Global choropleth (country polygons) for any World Bank indicator (e.g., CO2 per capita).
- Time slider to change the year and watch values move.
- Country drill-down: pick one or more countries and compare time series.
- Point tools (no key): Open-Meteo Air Quality (hourly) and NASA POWER Daily (temp and solar).
- Export the joined map data for a given year.

## Quickstart (Local)
1. Create a fresh Python environment (3.10–3.12 recommended).
2. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
3. Run the app:
   ```bash
   streamlit run app.py
   ```

## Deploy to Streamlit Community Cloud (Free)
1. Push this folder to a GitHub repo.
2. In Streamlit Community Cloud, create a new app from your repo.
3. Set `app.py` as the entry point and deploy.
4. No secrets required.

## Data Sources
- World Bank Indicators API — country-level annual series (no API key).
- Open-Meteo (Air Quality) — hourly air pollution (no API key).
- NASA POWER — daily temperature and solar irradiance (no API key).

MIT License © 2025
