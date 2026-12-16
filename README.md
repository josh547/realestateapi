# RealEstateAPI address lookup tester

A small local web page for trying out [RealEstateAPI](https://console.realestateapi.com). Type an address (suggestions come from the free AutoComplete endpoint), tick the endpoints you want, and see what each one returns:

- a summary card (owner, beds/baths, sq ft, year built, value, equity, last sale, taxes)
- one tab per endpoint, with three views: **Sections** (each data group as a table), **All fields** (every value flattened, with a filter box) and **Raw JSON**
- a "Download all JSON" button
- a map of the parcel boundary when **Parcel boundary** is checked, with a "Download GeoJSON" button (map tiles come from OpenStreetMap, so this part needs internet)
- a "Try any endpoint" box for calling any path with any JSON body

Endpoints wired in: AutoComplete, Property Detail, Comps (v3), AVM, Parcel, Involuntary Liens, Skip Trace. Property Detail and Comps are on by default; each checked endpoint is one call and may use credits.

## Run it (Windows)

```
pip install -r requirements.txt
copy .env.example .env
notepad .env          # paste your key after REALESTATEAPI_KEY=
python app.py
```

Then open http://127.0.0.1:5000.

Your key stays in `.env` on your machine (it is git-ignored). The browser only talks to the local Flask server, which adds the `x-api-key` header when it calls `api.realestateapi.com`.
