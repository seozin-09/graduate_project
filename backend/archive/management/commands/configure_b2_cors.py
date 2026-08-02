from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from archive.storage import b2_enabled, b2_client


class Command(BaseCommand):
    help = "Configure S3 CORS for direct browser presentation uploads to Backblaze B2."

    def add_arguments(self, parser):
        parser.add_argument(
            "--origin",
            action="append",
            required=True,
            help="Allowed frontend origin. Repeat this option for additional origins.",
        )
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        if not b2_enabled():
            raise CommandError("Set STORAGE_BACKEND=b2 and DIRECT_UPLOADS=True before configuring B2 CORS.")

        origins = list(dict.fromkeys(options["origin"]))
        cors_configuration = {
            "CORSRules": [
                {
                    "AllowedHeaders": ["*"],
                    "AllowedMethods": ["PUT", "GET", "HEAD"],
                    "AllowedOrigins": origins,
                    "ExposeHeaders": ["ETag"],
                    "MaxAgeSeconds": 3600,
                }
            ]
        }

        self.stdout.write(f"Bucket: {settings.B2_BUCKET_NAME}")
        self.stdout.write(f"Allowed origins: {', '.join(origins)}")
        if options["dry_run"]:
            self.stdout.write("Dry run complete. No CORS settings were changed.")
            return

        b2_client().put_bucket_cors(Bucket=settings.B2_BUCKET_NAME, CORSConfiguration=cors_configuration)
        self.stdout.write(self.style.SUCCESS("B2 S3 CORS configuration updated."))
