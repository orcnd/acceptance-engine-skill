import json
import urllib.request

RATES_URL = "https://rates.example.com/v1/latest"


def fetch_rates(url=RATES_URL):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return json.load(resp)
