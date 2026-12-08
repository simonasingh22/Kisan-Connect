import os
from urllib.parse import urlparse

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection
from django.db.models import Q
from pymongo.errors import PyMongoError

from accounts.models import User


def verify_atlas_database():
    uri = settings.MONGODB_URI
    database_name = settings.MONGODB_DATABASE
    parsed_uri = urlparse(uri)

    if (
        parsed_uri.scheme not in ('mongodb', 'mongodb+srv')
        or not parsed_uri.hostname
        or not parsed_uri.hostname.endswith('.mongodb.net')
    ):
        raise CommandError(
            'Refusing to provision outside MongoDB Atlas; configure an Atlas MONGODB_URI.'
        )
    if not database_name or connection.settings_dict.get('NAME') != database_name:
        raise CommandError(
            'Configured MongoDB database does not match MONGODB_DATABASE; no changes made.'
        )
    if connection.settings_dict.get('HOST') != uri:
        raise CommandError(
            'Configured MongoDB URI does not match the active database connection; no changes made.'
        )

    try:
        connection.ensure_connection()
        connection.connection[database_name].command('ping')
    except (DatabaseError, PyMongoError, ValueError):
        raise CommandError(
            'Could not verify the configured MongoDB Atlas database; no changes made.'
        ) from None

    return database_name


class Command(BaseCommand):
    help = 'Inspect or provision the configured Admin account in MongoDB Atlas.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--check',
            action='store_true',
            help='Verify Atlas and report Admin accounts without making changes.',
        )

    def handle(self, *args, **options):
        database_name = verify_atlas_database()
        username = os.environ.get('ADMIN_USERNAME', 'Admin').strip()
        if not username:
            raise CommandError('ADMIN_USERNAME must not be empty.')

        admins = list(
            User.objects.filter(
                Q(role=User.Role.ADMIN) | Q(is_superuser=True)
            ).order_by('username')
        )
        self.stdout.write(f'Verified MongoDB Atlas database: {database_name}')
        self._report_admins(admins)

        matching_users = list(User.objects.filter(username__iexact=username))
        if options['check']:
            if matching_users and not any(user in admins for user in matching_users):
                self.stdout.write(
                    self.style.WARNING(
                        f'Configured username "{username}" is already used by a non-Admin account.'
                    )
                )
            elif not admins:
                self.stdout.write('No Admin accounts found.')
            return

        if matching_users:
            existing = matching_users[0]
            if (
                len(matching_users) == 1
                and existing in admins
                and existing.is_superuser
                and existing.is_staff
                and existing.is_active
            ):
                configured_password = os.environ.get('ADMIN_PASSWORD')
                if configured_password and existing.check_password(configured_password):
                    self.stdout.write(
                        self.style.SUCCESS(
                            f'Admin account "{existing.username}" is already configured; '
                            'the configured password matches and no account data was changed.'
                        )
                    )
                    return
                if configured_password:
                    self.stdout.write(
                        self.style.WARNING(
                            f'Admin account "{existing.username}" exists, but the configured '
                            'password does not match; the account was not changed.'
                        )
                    )
                    raise CommandError(
                        'Existing Admin password differs from ADMIN_PASSWORD. '
                        'No changes were made; review it manually.'
                    )
                self.stdout.write(
                    self.style.WARNING(
                        f'Admin account "{existing.username}" is already configured; '
                        'ADMIN_PASSWORD was not set, so its password was not checked or changed.'
                    )
                )
                return
            raise CommandError(
                f'Configured username "{username}" already exists but is not a single '
                'active Admin superuser. No account was changed; review it manually.'
            )

        if admins:
            raise CommandError(
                'Existing Admin accounts were found. No new account was created; '
                'review the reported accounts before provisioning.'
            )

        password = os.environ.get('ADMIN_PASSWORD')
        if not password:
            raise CommandError('ADMIN_PASSWORD must be set before provisioning.')

        candidate = User(username=username)
        try:
            validate_password(password, user=candidate)
        except ValidationError as exc:
            raise CommandError('; '.join(exc.messages)) from None

        User.objects.create_superuser(username=username, password=password)
        self.stdout.write(
            self.style.SUCCESS(
                f'Admin account "{username}" was created in MongoDB Atlas. '
                'The password was stored as a Django password hash.'
            )
        )

    def _report_admins(self, admins):
        if not admins:
            return
        self.stdout.write('Existing Admin accounts:')
        for user in admins:
            self.stdout.write(
                '  '
                f'{user.username}: role={user.role}, '
                f'superuser={"yes" if user.is_superuser else "no"}, '
                f'staff={"yes" if user.is_staff else "no"}, '
                f'active={"yes" if user.is_active else "no"}'
            )
