#!/bin/sh
set -e

# nginx is bundled in the image only as a sample/template (nginx/nginx.conf).
# Off by default: for real load balancing you want nginx as its own container
# in front of multiple backend replicas (see docker-compose.yml), not bundled
# into every app instance. Set ENABLE_NGINX=true to run it in-container anyway
# (e.g. for a single-instance deployment where nginx just terminates/proxies).
if [ "${ENABLE_NGINX:-false}" = "true" ]; then
    echo "ENABLE_NGINX=true -> starting nginx (listening on :80)"
    nginx
fi

exec uvicorn backend_code:app --host 0.0.0.0 --port 8000
