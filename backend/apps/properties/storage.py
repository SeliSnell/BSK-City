from django.core.files.storage import storages
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateStorage:
    def __init__(self, alias="private"):
        self.alias = alias

    def __getattr__(self, name):
        return getattr(storages[self.alias], name)

    def url(self, name):
        raise ValueError("Private files do not have public URLs.")
