from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from lexicon.importer import import_release


class Command(BaseCommand):
    help = "Verify and import the noun release and optional verb, adjective and adverb collections."

    def add_arguments(self, parser):
        parser.add_argument("exports", type=Path, help="Frozen campaign's exports directory")
        parser.add_argument("--resources-root", type=Path, help="Slovko checkout containing sources/ and _ext/")
        parser.add_argument("--pilots-root", type=Path, help="Experiments directory containing the frozen research collections")

    def handle(self, *args, **options):
        try:
            metadata = import_release(options["exports"], options["resources_root"], options["pilots_root"])
        except (ValueError, OSError, KeyError) as exc:
            raise CommandError(str(exc)) from exc
        stats = metadata["stats"]
        self.stdout.write(f"{metadata['revision']}: {stats['nodes']} nouns, {stats['connected']} rooted, "
                          f"{stats['disconnected']} in separate branches; {stats['members']} senses.")
        for pilot in metadata.get("pilots", []):
            self.stdout.write(f"{pilot['revision']}: {pilot['concepts']} concepts, {pilot['senses']} senses.")
