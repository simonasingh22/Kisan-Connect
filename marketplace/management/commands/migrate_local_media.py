from pathlib import Path, PurePosixPath

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from cloudinary_storage.storage import MediaCloudinaryStorage

from marketplace.models import ProduceListing


class Command(BaseCommand):
    help = 'Safely copy existing local listing images to Cloudinary.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--execute',
            action='store_true',
            help='Upload missing images and update their database paths.',
        )

    def handle(self, *_args, **options):
        storage = ProduceListing._meta.get_field('image').storage
        if not isinstance(storage, MediaCloudinaryStorage):
            raise CommandError(
                'Cloudinary storage is not active. Set DEBUG=False and configure '
                'Cloudinary credentials before running this command.'
            )

        media_root = Path(settings.MEDIA_ROOT).resolve()
        upload_count = 0
        existing_count = 0
        missing_count = 0

        listings = ProduceListing.objects.exclude(image='').iterator()
        for listing in listings:
            image_name = listing.image.name
            local_path = (media_root / Path(*PurePosixPath(image_name).parts)).resolve()
            try:
                local_path.relative_to(media_root)
            except ValueError as exc:
                raise CommandError('A listing image path escapes MEDIA_ROOT.') from exc

            if not local_path.is_file():
                missing_count += 1
                self.stderr.write(f'Missing local image: {image_name}')
                continue

            if storage.exists(image_name):
                existing_count += 1
                continue

            if not options['execute']:
                upload_count += 1
                continue

            with local_path.open('rb') as image_file:
                saved_name = storage.save(
                    image_name,
                    File(image_file, name=local_path.name),
                )

            if not storage.exists(saved_name) or not storage.url(saved_name).startswith('https://'):
                raise CommandError(f'Cloudinary did not verify uploaded image: {image_name}')

            listing.image.name = saved_name
            listing.save(update_fields=['image'])
            upload_count += 1

        action = 'Uploaded' if options['execute'] else 'Would upload'
        self.stdout.write(
            f'{action}: {upload_count}; already present: {existing_count}; '
            f'missing local files: {missing_count}. Local media was not deleted.'
        )
