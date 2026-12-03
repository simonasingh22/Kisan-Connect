from django.core.management.base import BaseCommand, CommandError

from marketplace.category_data import PRODUCE_CATEGORIES
from marketplace.models import Category


class Command(BaseCommand):
    help = 'Preview or seed the produce categories used by the farmer listing form.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--apply',
            action='store_true',
            help='Create missing categories.',
        )

    def handle(self, *args, **options):
        existing_categories = {
            name.casefold(): Category.objects.filter(name__iexact=name).first()
            for name, _icon in PRODUCE_CATEGORIES
        }
        inactive_categories = [
            name
            for name, _icon in PRODUCE_CATEGORIES
            if existing_categories[name.casefold()] is not None
            and not existing_categories[name.casefold()].is_active
        ]
        if inactive_categories:
            raise CommandError(
                'Enable these existing categories in Admin before seeding: '
                + ', '.join(inactive_categories)
            )

        missing_categories = [
            (name, icon)
            for name, icon in PRODUCE_CATEGORIES
            if existing_categories[name.casefold()] is None
        ]
        if not options['apply']:
            self.stdout.write(
                f'Dry run: would create {len(missing_categories)} parent categories. '
                'Pass --apply to write them.'
            )
            return

        for name, icon in missing_categories:
            Category.objects.create(
                name=name,
                icon=icon,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Category seed complete: created {len(missing_categories)} parent categories; '
                'existing and legacy categories were left unchanged.'
            )
        )
