# Сведение трёх городов в одну таблицу и проверка качества данных.
# Результат: data/processed/weather_hourly.csv
import glob
import os
import pandas as pd

# Физические границы (как в lab2: всё за пределами считаем невозможным)
BOUNDS = {"t_out": (-50, 50), "ghi": (0, 1500)}
TZ_LOCAL = "Europe/Moscow"  # Краснодар, Майкоп, Сочи: UTC+3

os.makedirs("data/processed", exist_ok=True)
frames = []

for path in sorted(glob.glob("data/raw/*_nasa_power.csv")):
    city = os.path.basename(path).replace("_nasa_power.csv", "")
    d = pd.read_csv(path, parse_dates=["time_utc"])
    d["city"] = city

    # Сочи взят из Open-Meteo: радиация там отнесена к КОНЦУ часа,
    # а в NASA POWER к началу. Сдвигаем ghi на 1 час назад (температуру не трогаем).
    if city.lower() == "sochi":
        d = d.sort_values("time_utc").reset_index(drop=True)
        d["ghi"] = d["ghi"].shift(-1)  # последний час станет пустым (это уже 2026 г. по МСК)

    # UTC -> местное время (без указания пояса в итоговой колонке)
    d["time"] = (d["time_utc"].dt.tz_localize("UTC")
                 .dt.tz_convert(TZ_LOCAL).dt.tz_localize(None))

    print(f"\n=== {city} ===")
    print(f"Период: {d['time'].min()} .. {d['time'].max()}, строк: {len(d)}")

    # Пропуски
    print("Пропуски, %:")
    print((d[["t_out", "ghi"]].isna().mean() * 100).round(3).to_string())

    # Дубликаты по времени
    print("Дубликатов по времени:", d["time"].duplicated().sum())

    # Постоянство шага
    steps = d["time"].sort_values().diff().dropna().value_counts()
    print("Шаги между записями:", steps.to_dict())

    # Физические границы
    for col, (lo, hi) in BOUNDS.items():
        bad = ((d[col] < lo) | (d[col] > hi)).sum()
        print(f"{col}: вне [{lo}, {hi}] -> {bad}")

    frames.append(d)

df = pd.concat(frames, ignore_index=True)
df = df.sort_values(["city", "time"]).reset_index(drop=True)
df = df[["city", "time", "time_utc", "t_out", "ghi"]]

df.to_csv("data/processed/weather_hourly.csv", index=False)
print(f"\nСохранено: data/processed/weather_hourly.csv, {df.shape[0]} строк")
print("Строк по городам:")
print(df["city"].value_counts().to_string())