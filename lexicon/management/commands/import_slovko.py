from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from lexicon.importer import import_release


class Command(BaseCommand):
    help = "Verify and import the 3,500-noun Slovko release into the local preview."

    def add_arguments(self, parser):
        parser.add_argument("exports", type=Path, help="Frozen campaign's exports directory")
        parser.add_argument("--resources-root", type=Path, help="Slovko checkout containing sources/ and _ext/")

    def handle(self, *args, **options):
        try:
            metadata = import_release(options["exports"], options["resources_root"])
        except (ValueError, OSError, KeyError) as exc:
            raise CommandError(str(exc)) from exc
        stats = metadata["stats"]
        self.stdout.write(f"{metadata['revision']}: {stats['nodes']} nouns, {stats['connected']} rooted, "
                          f"{stats['disconnected']} in separate branches; {stats['members']} senses.")
