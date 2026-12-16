"""Download OpenStreetMap health facilities and points of interest for India.

The Humanitarian OpenStreetMap Team publishes country exports on HDX (data.humdata.org); these are
OpenStreetMap data under the ODbL, so the app credits OpenStreetMap contributors wherever it shows them.
"""
import pathlib
import urllib.request

RAW = pathlib.Path(__file__).resolve().parents[3] / 'aagah-data' / 'raw' / 'osm'
BASE = 'https://production-raw-data-api.s3.amazonaws.com/ISO3/IND/_layers/osm/'
FILES = {'health.parquet': 'health_facilities.parquet', 'poi.parquet': 'points_of_interest.parquet'}

if __name__ == '__main__':
    RAW.mkdir(parents=True, exist_ok=True)
    for local, remote in FILES.items():
        print('downloading', remote)
        urllib.request.urlretrieve(BASE + remote, RAW / local)
