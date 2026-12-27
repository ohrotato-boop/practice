# Климат и потребность в отоплении

**Вопрос.** Как климат Краснодара, Майкопа и Сочи определяет потребность в тепле и какая система отопления даёт самое дешёвое тепло разным потребителям.

## Запуск
Из корня проекта:

    pip install -r requirements.txt
    python notebooks/02_merge_and_check.py
    python notebooks/03_daily_and_gsop.py
    python notebooks/04_heat_demand.py
    python notebooks/05_heat_pump_cop.py
    python notebooks/06_lcoh_all.py
    python notebooks/07_gas_vs_heatpump.py
    python notebooks/08_figures.py
    python notebooks/09_dataset.py

Скрипты 01 и 01b заново скачивают погоду (нужен интернет): сначала 01, потом 01b.
В 01 города задаются вручную (CITY, LAT, LON). 

## Результаты
- ГСОП: Краснодар 2205, Майкоп 2230, Сочи 1133 °C·сут.
- При базовых допущениях самое дешёвое тепло даёт газовый котёл, затем пеллетный.
- Гипотеза о преимуществе тепловых насосов не подтвердилась.
- В сценариях для частного дома насосы становятся конкурентнее при дорогом подключении газа.

Отчёт: `report/report.pdf`.
