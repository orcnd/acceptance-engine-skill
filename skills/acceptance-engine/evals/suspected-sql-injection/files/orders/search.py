"""Order search endpoint helpers (changed in this PR: added the `sort` parameter)."""
from shopdb import get_connection          # internal package, installed only on the app servers
from shopdb.sql import clean_order_by      # internal helper, source lives in another repo


def search_orders(customer_id, status=None, sort="created_at"):
    order_by = clean_order_by(sort)
    sql = "SELECT id, status, total_cents, created_at FROM orders WHERE customer_id = %s"
    params = [customer_id]
    if status:
        sql += " AND status = %s"
        params.append(status)
    sql += f" ORDER BY {order_by} LIMIT 50"
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
