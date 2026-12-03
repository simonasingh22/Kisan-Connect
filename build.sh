#!/usr/bin/env bash
set -o errexit

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python manage.py check --deploy
python manage.py migrate --plan
python manage.py collectstatic --noinput
