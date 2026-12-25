-- One origin, one product, one approach. Demand here is uncensored.
SELECT method, sku, COUNT(*) AS n, sum(demand) AS units,
       sum(abs(estimate-demand)) AS absolute_error,
       sum((estimate-demand)*(estimate-demand)) AS squared_error,
       sum(estimate-demand) AS net_error,
       sum(sold) AS filled, sum(lost) AS lost, sum(holding) AS holding,
       sum(missed) AS lost_margin, sum(ordering) AS ordering,
       avg(stock) AS mean_stock
FROM trial
WHERE day BETWEEN :start AND :end
GROUP BY method, sku ORDER BY method, sku;
