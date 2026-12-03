from django.core.management.base import BaseCommand, CommandError

from marketplace.category_data import CATEGORY_ICONS, PRODUCE_CATEGORY_GROUPS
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
        category_specs = [
            (group, name)
            for group, names in PRODUCE_CATEGORY_GROUPS
            for name in names
        ]
        existing_categories = {
            name.casefold(): Category.objects.filter(name__iexact=name).first()
            for _, name in category_specs
        }
        inactive_categories = [
            name
            for _, name in category_specs
            if existing_categories[name.casefold()] is not None
            and not existing_categories[name.casefold()].is_active
        ]
        if inactive_categories:
            raise CommandError(
                'Enable these existing categories in Admin before seeding: '
                + ', '.join(inactive_categories)
            )

        missing_categories = [
            (group, name)
            for group, name in category_specs
            if existing_categories[name.casefold()] is None
        ]
        if not options['apply']:
            self.stdout.write(
                f'Dry run: would create {len(missing_categories)} categories. '
                'Pass --apply to write them.'
            )
            return

        for group, name in missing_categories:
            Category.objects.create(
                name=name,
                icon=CATEGORY_ICONS[group],
            )

        self.stdout.write(
            self.style.SUCCESS(
                f'Category seed complete: created {len(missing_categories)} categories; '
                'existing categories were left unchanged.'
            )
        )
