from django.db import models

from .citations import publications_for


class Release(models.Model):
    """One atomically replaced, verified release."""
    revision = models.CharField(primary_key=True, max_length=100)
    metadata = models.JSONField()

    @classmethod
    def dataset_citations(cls):
        metadata = cls.objects.values_list("metadata", flat=True).first()
        return [record for record in publications_for(metadata or {}) if record["kind"] == "dataset"]


class Synset(models.Model):
    """Compact list/search index. Large lexical records live in a separate table."""
    id = models.CharField(primary_key=True, max_length=100)
    pos = models.CharField(max_length=1, default="n")
    label = models.TextField()
    label_kind = models.CharField(max_length=12)
    definition = models.TextField()
    lemmas = models.JSONField()
    connected = models.BooleanField(null=True)
    depth = models.PositiveIntegerField(null=True)
    held = models.BooleanField()
    needs_review = models.BooleanField()
    sort_key = models.TextField()
    lemma_key = models.TextField()
    search_text = models.TextField()


class SynsetDetail(models.Model):
    synset = models.OneToOneField(Synset, primary_key=True, on_delete=models.CASCADE, related_name="record")
    payload = models.JSONField()
