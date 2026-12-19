#!/usr/bin/env sh
set -eu

cd "$(dirname "$0")"

if [ ! -f .env ]; then
    cp .env.example .env
    echo "Created .env from .env.example. Review its settings before continuing."
fi

if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi

.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python manage.py migrate --noinput

superuser_count=$(
    .venv/bin/python manage.py shell --verbosity 0 -c \
        "from django.contrib.auth import get_user_model; print(get_user_model().objects.filter(is_superuser=True).count())" \
        | tail -n 1
)
case "$superuser_count" in
    0)
        .venv/bin/python manage.py createsuperuser
        ;;
    ''|*[!0-9]*)
        echo "Unable to determine whether a superuser already exists." >&2
        exit 1
        ;;
    *)
        echo "An existing superuser was found; skipping account creation."
        ;;
esac

.venv/bin/python manage.py collectstatic --noinput

echo "Setup complete. Start the application with the deployment command in README.md."
