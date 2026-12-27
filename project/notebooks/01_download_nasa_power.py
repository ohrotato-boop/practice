import os
import time
import calendar
import requests
import pandas as pd

# ---------- НАСТРОЙКИ ----------
CITY = "Sochi"     
LAT = 43.5883             
LON = 39.7300              
YEAR_START = 2016
YEAR_END = 2025
# ---------------------------------------------

if LAT is None or LON is None:
    raise SystemExit("LAT и LON не указанны")

URL = "https://power.larc.nasa.gov/api/temporal/hourly/point"
PARAMS_NASA = "T2M,ALLSKY_SFC_SW_DWN"  
os.makedirs("data/raw", exist_ok=True)
frames = []

for year in range(YEAR_START, YEAR_END + 1):
    for month in range(1, 13):
        last_day = calendar.monthrange(year, month)[1]
        query = {
            "parameters": PARAMS_NASA,
            "community": "RE",
            "latitude": LAT,
            "longitude": LON,
            "start": f"{year}{month:02d}01",
            "end": f"{year}{month:02d}{last_day:02d}",
            "format": "JSON",
            "time-standard": "UTC",
        }
        for attempt in range(3):
            r = requests.get(URL, params=query, timeout=120)
            if r.status_code == 200:
                break
            print(f"{year}-{month:02d}: код {r.status_code}, попытка {attempt + 1}")
            time.sleep(5)
        else:
            print(f"{year}-{month:02d}: пропущен")
            continue

        data = r.json()
        if year == YEAR_START and month == 1:
            print("Единицы:", {k: v.get("units") for k, v in data.get("parameters", {}).items()})

        par = data["properties"]["parameter"]
        part = pd.DataFrame({k: pd.Series(v) for k, v in par.items()})
        part.index = pd.to_datetime(part.index, format="%Y%m%d%H")
        frames.append(part)
        print(f"{year}-{month:02d}: ok, строк {len(part)}")
        time.sleep(1) 

df = pd.concat(frames).sort_index()
df.index.name = "time_utc"
df = df.rename(columns={"T2M": "t_out", "ALLSKY_SFC_SW_DWN": "ghi"})
df = df.replace(-999, pd.NA) 

out = f"data/raw/{CITY}_nasa_power.csv"
df.to_csv(out)
print(f"Сохранено: {out}, строк {len(df)}, пропусков:\n{df.isna().sum()}")
