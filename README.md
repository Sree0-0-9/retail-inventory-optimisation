# Retail supply chain and inventory optimisation

**Sreenath Suman | Independent study | Synthetic data**

Python, SQLite, NumPy, pandas, Power BI and DAX. All amounts are NZD. No employer records or actual business outcomes.

## How much stock protects service at the lowest cost?

**3.0x safety buffer.** The two best policies were NZ$0.75 apart in validation. With supplier delays, 3.0x filled 98.2% of demand and 3.5x filled 98.9%. Check the cost before choosing.

The 3.0x buffer meets the 97% overall fill target in the final 112 days. Compare missed margin with carrying and order costs. Check Coffee first for availability.

| Product | Demand | Lost units | Avg stock | Policy cost |
|---|---|---|---|---|
| Cocoa | 1398 | 0 | 42.2 | $352 |
| Coffee | 2740 | 32 | 55.4 | $575 |
| Oats | 3582 | 0 | 62.5 | $366 |
| Rice | 4845 | 0 | 74.5 | $381 |
| Soap | 2165 | 0 | 48.3 | $346 |
| Tea | 4223 | 4 | 64.2 | $370 |

The cost includes lost margin, ordering and holding. It excludes the normal purchase cost of units sold.

**[Forecasting extension](forecast/README.md)**: Compare three daily demand forecasts, test their effect on lost sales and inventory cost, and repeat the test under supplier delays.

## Power BI dashboard

[![Power BI: how larger inventory buffers change unfilled demand, policy cost and holding cost](screenshots/Inventory_Planning.png)](screenshots/Inventory_Planning.png?raw=true)

## Demand forecasting

In the simulation, repeating last week's demand cost least with reliable deliveries. Weekday regression had the lowest forecast error and cost least when deliveries were delayed. [Review the backtest](forecast/README.md) or [open the forecast report](forecast/PowerBI/Demand_Forecast.pbix).

![Power BI: forecast accuracy and inventory costs with standard and delayed deliveries](forecast/screenshots/Demand_Forecast.png)

## Explore

![Retail supply chain and inventory optimisation dashboard](Preview.png)

Open **Dashboard.html** locally in a browser. No login, connection or Python installation is needed to use it. Select zero buffer, then compare it with the validation choice. Look at lost units, average stock and cost separately. The fill target is for the full portfolio.

## How the analysis works

1. Generated 280 days of uncensored demand for six products. SQL uses the preceding 28 days for the forecast and population variance. Each morning receive orders, review inventory including open orders, then fulfil demand.
2. Target units = mean daily demand times (lead days + 1) plus the buffer multiplier times daily standard deviation times the square root of (lead days + 1). Round orders up to six units. Unserved demand is lost.
3. Days 57 to 168 select one of ten multipliers. Days 169 to 280 compare it with zero buffer on identical demand. Both periods start after a separate 28 day inventory warm up. Annual holding rate 22%, NZ$3 per order, lost contribution 35% of unit cost.
4. Stress scenario: without warning, orders on every fifth calendar date (starting day 1) take two extra days, including during warm up. Demand and forecast rules do not change. This is a scenario, not an estimate of actual delays. No expiry or capacity limits.

## Reproduce and check

Use Python 3.12 in a fresh environment in this directory. The seeded generator in [build.py](build.py) creates inputs in memory. [analysis.sql](analysis.sql) runs in SQLite. Assertions stop the build on failed checks.

~~~sh
python -m pip install -r requirements.txt
python build.py
~~~

Result tables: [policy_selection](results/policy_selection.csv), [summary](results/summary.csv), [supplier_delay](results/supplier_delay.csv). Summary grain: one row per sku and buffer. Rates in CSV files are proportions, not percentages. The HTML, Power BI source and this overview are generated. Edit the sources before rebuilding.

## Power BI

[Open the standalone Power BI report](PowerBI/Inventory_Planning.pbix). The PBIX contains the refreshed synthetic snapshot and the revised Desktop layout. Rebuilding the source does not update this snapshot.

Open PowerBI/Study.pbip with its Report and SemanticModel folders intact. Refresh the embedded summary and compare the table with [the SQL and Python output](results/summary.csv). [Measures.dax](PowerBI/Measures.dax) is a grouped query. Where alternative scenarios, stages or cohort ages repeat the same population, measures suppress misleading totals. For a live CSV connection set the text parameter SourcePath to the absolute path of summary.csv and use [the optional query](PowerBI/Refresh-from-CSV.pq).

The Power BI report shows the core summary, not every diagnostic in the HTML.
