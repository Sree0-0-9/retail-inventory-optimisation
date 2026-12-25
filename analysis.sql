-- Forecast inputs are available at the morning order cutoff. Never include today's demand.
SELECT sku, day, demand, lead, cost,
       avg(demand) OVER w AS forecast,
       avg(demand*demand) OVER w AS second_moment,
       count(*) OVER w AS observations
FROM history
WINDOW w AS (PARTITION BY sku ORDER BY day ROWS BETWEEN 28 PRECEDING AND 1 PRECEDING)
ORDER BY sku,day;
