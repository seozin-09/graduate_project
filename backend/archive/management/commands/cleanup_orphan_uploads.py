from django.core.management.base import BaseCommand
from django.utils import timezone

from archive.models import PresentationUpload
from archive.storage import delete_object


class Command(BaseCommand):
    help = "Delete expired or unattached presentation upload tickets and their B2 objects."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        queryset = PresentationUpload.objects.filter(
            status__in=[PresentationUpload.Status.PENDING, PresentationUpload.Status.UPLOADED],
            expires_at__lt=timezone.now(),
            project__isnull=True,
        )
        count = queryset.count()
        self.stdout.write(f"Found {count} orphan upload(s).")

        for ticket in queryset:
            self.stdout.write(f"{ticket.id} {ticket.status} {ticket.object_key}")
            if dry_run:
                continue
            if ticket.status == PresentationUpload.Status.UPLOADED:
                delete_object(ticket.object_key)
            ticket.delete()

        if dry_run:
            self.stdout.write("Dry run complete. No objects or rows were deleted.")
        else:
            self.stdout.write("Cleanup complete.")
