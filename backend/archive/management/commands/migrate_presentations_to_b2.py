import mimetypes

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from archive.models import GraduationProject
from archive.storage import b2_enabled, build_object_key, head_object, put_object, validate_presentation_metadata


class Command(BaseCommand):
    help = "Move existing local presentation files to Backblaze B2 and keep their object keys on GraduationProject."

    def add_arguments(self, parser):
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        dry_run = options["dry_run"]
        projects = GraduationProject.objects.exclude(presentation_file="").exclude(presentation_file__isnull=True)
        self.stdout.write(f"Found {projects.count()} presentation file(s).")

        if not dry_run and not b2_enabled():
            raise CommandError("Set STORAGE_BACKEND=b2 and DIRECT_UPLOADS=True before running the migration.")

        for project in projects.select_related("year"):
            original_name = project.presentation_original_name or project.presentation_file.name.rsplit("/", 1)[-1]
            content_type = project.presentation_content_type or mimetypes.guess_type(original_name)[0] or "application/octet-stream"

            if project.presentation_file.name.startswith(f"presentations/{project.year.year}/"):
                self.stdout.write(f"skip existing object key: project={project.id} key={project.presentation_file.name}")
                continue

            try:
                local_path = project.presentation_file.path
            except NotImplementedError as exc:
                raise CommandError("Current storage does not expose a local path.") from exc

            size = project.presentation_size or project.presentation_file.size
            validate_presentation_metadata(original_name, content_type, size)
            object_key = build_object_key(project.year.year, original_name)
            self.stdout.write(f"project={project.id} {local_path} -> {object_key}")

            if dry_run:
                continue

            try:
                head_object(object_key)
                self.stdout.write(f"already exists: {object_key}")
            except Exception:
                with open(local_path, "rb") as file_obj:
                    put_object(object_key, file_obj, content_type)

            project.presentation_file.name = object_key
            project.presentation_original_name = original_name
            project.presentation_content_type = content_type
            project.presentation_size = size
            project.save(
                update_fields=[
                    "presentation_file",
                    "presentation_original_name",
                    "presentation_content_type",
                    "presentation_size",
                    "updated_at",
                ]
            )

        if dry_run:
            self.stdout.write("Dry run complete. No files were uploaded and no rows were changed.")
        else:
            self.stdout.write("Migration complete.")
