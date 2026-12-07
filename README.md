# Water Point Maintenance Planner

An interactive dashboard for rural water point failure prediction and maintenance scheduling.

## Features
- Ranked water point maintenance list
- Interactive geographic risk map
- Crew visit route
- CSV downloads

## Run locally
pip install -r requirements.txt
streamlit run app.py

## Dashboard Filters: Understanding Show Top N

The dashboard provides three filtering controls:

- **Region:** Filters water points by selected region.
- **Risk Tier:** Filters water points by High, Medium, or Low risk.
- **Show Top N:** Controls how many highest-priority records appear in the Ranked Maintenance List.

### Important behaviour

The Show Top N slider affects only the ranked maintenance table.

It does NOT limit:
- Water points displayed on the interactive map.
- Water points included in the filtered crew route.

Region and Risk Tier filters affect the ranked list, interactive map, and crew route.

This design allows users to view the geographical distribution of all matching water points while focusing on a smaller number of high-priority records in the table.
