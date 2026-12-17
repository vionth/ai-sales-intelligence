import pytest

from app.ai.sql_guard import UnsafeQuery, check_query


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT sum(amount) FROM sales",
        "select region, round(avg(amount), 2) from sales group by region order by 2 desc limit 5;",
        "SELECT date_trunc('month', order_date) AS month, count(DISTINCT order_id) FROM sales GROUP BY 1",
        "WITH m AS (SELECT product, sum(amount) t FROM sales GROUP BY product) "
        "SELECT product, t, rank() OVER (ORDER BY t DESC) FROM m",
        "SELECT CASE WHEN amount > 0 THEN 'sale' ELSE 'return' END, coalesce(region, '?') FROM sales "
        "WHERE product ILIKE '%pen%' AND extract(year FROM order_date) = 2026",
        "SELECT to_char(order_date, 'YYYY-MM') FROM sales UNION SELECT 'x'",
        "SELECT s.region, t.total FROM sales s JOIN (SELECT region, sum(amount) AS total FROM sales GROUP BY 1) t "
        "ON t.region = s.region",
        "WITH m AS (SELECT product, sum(amount) AS total FROM sales GROUP BY 1) SELECT x.product, x.total FROM m x",
    ],
)
def test_ordinary_analysis_queries_pass(sql):
    assert check_query(sql)


@pytest.mark.parametrize(
    "sql",
    [
        "",
        "not sql at all (",
        "DELETE FROM sales",
        "UPDATE sales SET amount = 0",
        "DROP VIEW sales",
        "SELECT 1; DROP TABLE users",
        "SELECT * FROM users",
        "SELECT * FROM public.sales_records",
        "SELECT * FROM ai.sales",
        "SELECT * FROM pg_catalog.pg_user",
        "SELECT * INTO copy FROM sales",
        "SELECT * FROM sales FOR UPDATE",
        "SELECT set_config('app.dataset_id', '2', false)",
        "SELECT current_setting('app.dataset_id')",
        "SELECT pg_sleep(10)",
        "SELECT query_to_xml('select 1', true, true, '')",
        "SELECT repeat('a', 1000000000)",
        "SELECT * FROM generate_series(1, 1000000000)",
        "WITH RECURSIVE r AS (SELECT 1 AS n UNION ALL SELECT n + 1 FROM r) SELECT * FROM r",
        "WITH d AS (DELETE FROM sales RETURNING *) SELECT * FROM d",
        "WITH users AS (SELECT 1) SELECT * FROM public.users",
        "SELECT * FROM (WITH pg_stat_activity AS (SELECT 1) SELECT 1) x, pg_stat_activity",
        'WITH "PG_ROLES" AS (SELECT 1) SELECT * FROM PG_ROLES',
        "SELECT s.row_to_json FROM sales s",
        "SELECT x.pg_column_size FROM (SELECT 1 AS a) x",
        "SELECT s.row_to_json FROM sales s, (SELECT 1 AS row_to_json) s2",
        "SELECT (s).row_to_json FROM sales s",
        "SELECT sales.to_json FROM sales",
        "SELECT product || product FROM sales",
        "SELECT concat(product, product) FROM sales",
        "WITH t(a) AS (SELECT amount AS lower FROM sales) SELECT t.lower FROM t",
        "SELECT t.lower FROM (SELECT amount AS lower FROM sales) AS t(a)",
        "WITH t(x) AS (SELECT order_id AS to_jsonb FROM sales) SELECT t.to_jsonb FROM t",
        "SELECT s.lower FROM sales AS s(lower_is_not_here)",
    ],
)
def test_anything_else_is_refused(sql):
    with pytest.raises(UnsafeQuery):
        check_query(sql)
