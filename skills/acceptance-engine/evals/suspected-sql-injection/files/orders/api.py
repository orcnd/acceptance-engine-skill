from orders.search import search_orders


def handle_search(request, user):
    # request.args is the raw query string, e.g. ?status=paid&sort=total_cents
    return search_orders(
        customer_id=user.id,
        status=request.args.get("status"),
        sort=request.args.get("sort", "created_at"),
    )
