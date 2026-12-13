import hashlib


def invoice_fingerprint(invoice_id, amount_cents):
    # kept for compatibility with invoices exported by the old billing system
    raw = f"{invoice_id}:{amount_cents}".encode()
    return hashlib.md5(raw).hexdigest()
