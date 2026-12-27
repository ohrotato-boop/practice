import os
import shutil
import requests
import pandas as pd

LAT = 43.5883
LON = 39.7300
YEAR_START = 2016
YEAR_END = 2025
URL = "https://archive-api.open-meteo.com/v1/archive"

RAW = os.path.join("data", "raw")
NEW_FILE = os.path.join(RAW, "sochi_nasa_power.csv")         
OLD_BACKUP = os.path.join(RAW, "sochi_nasa_power_OLD.bak")    

parts = []
for year in range(YEAR_START, YEAR_END + 1):
    params = {
        "latitude": LAT,
        "longitude": LON,
        "start_date": f"{year}-01-01",
        "end_date": f"{year}-12-31",
        "hourly": "temperature_2m,shortwave_radiation",
        "timezone": "GMT",       
    }
    r = requests.get(URL, params=params, timeout=120)
    r.raise_for_status()
    js = r.json()
    if year == YEAR_START:
        print("Высота ячейки, м:", js.get("elevation"))
    h = js["hourly"]
    df = pd.DataFrame({
        "time_utc": pd.to_datetime(h["time"]),
        "t_out": h["temperature_2m"],     
        "ghi": h["shortwave_radiation"],  
    })
    parts.append(df)
    print(year, "строк:", len(df))

data = pd.concat(parts, ignore_index=True)
data["time_utc"] = data["time_utc"].dt.strftime("%Y-%m-%d %H:%M:%S")

if os.path.exists(NEW_FILE) and not os.path.exists(OLD_BACKUP):
    shutil.copy(NEW_FILE, OLD_BACKUP)
    print("Старый файл NASA сохранён как", OLD_BACKUP)

data.to_csv(NEW_FILE, index=False)
print("Сохранено:", NEW_FILE, "| строк:", len(data), "| пропусков t_out:", data["t_out"].isna().sum())
print(data.head(3))
