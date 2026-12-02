#!/bin/sh
# Container start: prepare /data, fetch the authors' processor files once, check everything, then serve.
set -eu

mkdir -p /data/assets/phi35 /data/assets/phi3 /data/hf /data/feedback

if ! python /opt/aims_basement/tools/fetch_author_assets.py --check >/dev/null 2>&1; then
    echo "Fetching the authors' processor files (once)..."
    python /opt/aims_basement/tools/fetch_author_assets.py
fi

echo "Start-up check..."
python -m demo.preflight

# One worker: the model lives in this process and answers one request at a time.
exec uvicorn demo.serve:app --host 0.0.0.0 --port 8000 --workers 1
