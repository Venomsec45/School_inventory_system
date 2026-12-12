FROM ubuntu/python:3.14-26.04_stable

# Alpine instead of Debian-slim: far fewer OS packages, so far fewer CVEs for
# a scanner to flag. nginx is included here only as a placeholder/sample for
# an in-container reverse proxy (see nginx/nginx.conf). It is OFF by default
# -- see docker-entrypoint.sh and ENABLE_NGINX below. curl is just for the
# HEALTHCHECK below. build-base/libffi-dev are only needed if a package below
# has no prebuilt musllinux wheel and must compile from source.
RUN apk add --no-cache nginx curl \
    && apk add --no-cache --virtual .build-deps build-base libffi-dev
WORKDIR /app

# Install Python deps in their own layer so code changes don't bust the cache.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
    && apk del .build-deps

# App source. Listed explicitly (not `COPY . .`) so dev/test-only files
# (locustfile.py, email_send.py, .env, .venv, .git, ...) never end up in the
# image even if .dockerignore is edited later.
COPY backend_code.py config.py database_connection.py redis_connection.py schema.sql ./

# Sample/template nginx site config -- edit nginx/nginx.conf to add your real
# upstream servers and proxy rules before using this as a load balancer.
# Alpine's nginx loads site configs from /etc/nginx/http.d/, not conf.d/.
COPY nginx/nginx.conf /etc/nginx/http.d/default.conf

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Real settings (DB_*, BREVO_*, REDIS_*, SENDER_EMAIL) come from the
# environment at run time (see .env.example) -- never bake secrets into the
# image.

EXPOSE 8000 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD curl -fs http://localhost:8000/ || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
