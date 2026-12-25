# Retail demand forecasting and inventory cost

Sreenath Suman | Independent extension | Python, Statsmodels, SQLite, Power BI and DAX

**Does the most accurate forecast also minimise inventory cost?** Not in this simulation. The weekday model had the lowest daily forecast error. Repeating last week's demand cost less when suppliers were on time but more when they were late.

Open [Dashboard.html](Dashboard.html) locally. Select a forecast and switch the chart from all products to Coffee. Weekly lines aggregate daily forecasts made at different times. The cost panel always covers all six products.

| Method | MAE | RMSE | WAPE | Lost units | Standard cost | Delayed cost |
|---|---:|---:|---:|---:|---:|---:|
| 28 day mean | 7.20 | 9.62 | 25.54% | 36 | $2,390.59 | $3,099.80 |
| Previous week | 8.77 | 11.45 | 31.10% | 31 | $2,190.37 | $3,161.10 |
| Weekday regression | 6.51 | 8.67 | 23.08% | 28 | $2,372.27 | $2,870.44 |

**Decision:** trial weekday regression for disruption resilience, not as a guaranteed cost saving. The previous week method placed 49 fewer orders than regression under normal supply, saving NZ$147 in order fees alone. Under the specified delays, regression instead cost NZ$290.65 less overall than repeating last week. Check sensitivity to supplier reliability and ordering fees before rollout. These are hypothetical policy costs, not measured savings.

## Backtest design

- Reuse the [original demand generator and simulator](../build.py) unchanged. The series contains 280 days of synthetic uncensored demand for six products at one distribution centre. It has a weekly pattern, not a full annual cycle.
- Forecast every morning before observing sales. Compare a trailing 28 day mean, the same day last week and ordinary least squares with seven weekday indicators and no intercept, trained on up to 84 prior days. The last model estimates the mean for each weekday. No future observations enter a fit.
- [Validation](results/validation.csv) covers days 57 through 168. Select the lowest WAPE at or above 97% overall fill. All methods qualify. Freeze that choice before [testing](results/comparison.csv) on days 169 through 280. Each window has 28 unscored days for stock to settle. Later predictions may use earlier test days as they become observable.
- Assess 672 daily forecasts per method. MAE averages absolute unit errors, RMSE is the square root of mean squared errors, WAPE divides summed absolute errors by total demand. Bias is forecast minus actual per observation. [Daily evidence](results/daily.csv) uses day numbers starting at one.
- Order against total forecast demand over lead time plus one day. Keep the original 3x buffer and trailing variance, six unit cartons, 22% annual carrying cost, $3 per order and missed contribution of 35% of unit cost. Unfilled demand is lost. Stock holding is charged on daily closing inventory. Purchase cost is excluded.
- [Supplier stress](results/supplier_delay.csv) adds two days to orders placed on days 1, 6, 11 and every fifth calendar day thereafter, including during warm up. Neither lead times nor the delay pattern are learned. The code checks the original 3x result for each product. [SQL](analysis.sql) computes errors and cost components without averaging product percentages.

## Power BI Desktop

![Forecast errors, lost units and costs under two delivery scenarios](screenshots/Demand_Forecast.png)

Compare the cost columns under normal supply and delayed delivery. The method with the lowest forecast error is not always the cheapest to operate.

The [standalone Power BI report](PowerBI/Demand_Forecast.pbix) includes the data shown above. The script below rebuilds the simpler PBIP source project, not the standalone PBIX.

## Reproduce locally

Use Python 3.12 in a fresh virtual environment in this folder. The build needs no network once dependencies are installed.

~~~sh
python -m pip install -r requirements.txt
python study.py
~~~

The script checks the calculations and rebuilds [results](results), the offline dashboard and the [Power BI project](PowerBI/Study.pbip). Keep both Power BI subfolders beside the PBIP. In Power BI Desktop, open the project and refresh the embedded [summary](results/summary.csv). [Measures.dax](PowerBI/Measures.dax) contains a grouped query. For a file connection instead, define a text parameter called SourcePath with the absolute CSV path and use [this query](PowerBI/Refresh-from-CSV.pq). The native report covers the main comparisons. The interactive case study includes additional detail. The screenshot below is the HTML version.

Keep this folder inside the original retail study. The script reads the parent files but never rewrites them.

![Forecast comparison](Preview.png)
