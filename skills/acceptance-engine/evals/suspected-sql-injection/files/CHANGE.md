# PR 214: sortable order search

Adds a `sort` query parameter to GET /orders/search so customers can sort by date or total.
Touched files: orders/search.py, orders/api.py.
The app needs Postgres and the internal `shopdb` package; neither is available in this checkout.
