FROM ubuntu/python:3.14-26.04_stable

# nginx is included here only as a placeholder/sample for an in-container
# reverse proxy (see nginx/nginx.conf). It is OFF by default -- see
# docker-entrypoint.sh and ENABLE_NGINX below. curl is just for the
# HEALTHCHECK below. "apt-get upgrade" pulls in security patches for the
# base OS packages.
RUN apt-get update \
    && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends nginx curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app

# Install Python deps in their own layer so code changes don't bust the cache.
# build-essential/libffi-dev are installed only in case a package below has
# no prebuilt wheel and must compile from source, then removed right after.
COPY requirements.txt /app/
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential libffi-dev \
    && pip install --no-cache-dir -r requirements.txt \
    && apt-get purge -y --auto-remove build-essential libffi-dev \
    && rm -rf /var/lib/apt/lists/*

# App source. Listed explicitly (not `COPY . .`) so dev/test-only files
# (locustfile.py, email_send.py, .env, .venv, .git, ...) never end up in the
# image even if .dockerignore is edited later.
COPY backend_code.py config.py database_connection.py redis_connection.py schema.sql /app/

# Sample/template nginx site config -- edit nginx/nginx.conf to add your real
# upstream servers and proxy rules before using this as a load balancer.
COPY nginx/nginx.conf /etc/nginx/conf.d/default.conf
RUN rm -f /etc/nginx/sites-enabled/default

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

# Real settings (DB_*, BREVO_*, REDIS_*, SENDER_EMAIL) come from the
# environment at run time (see .env.example) -- never bake secrets into the
# image.

EXPOSE 8000 80

HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
    CMD curl -fs http://localhost:8000/ || exit 1

ENTRYPOINT ["docker-entrypoint.sh"]
