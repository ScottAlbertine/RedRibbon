from typing import Annotated

from fastapi import Depends

from deps.fastapi_dependencies import RequestPathSegments
from exceptions import InvalidRevision
from revision import Revision

VALID_REVISION_STRS = [
    "2024-01-15",
    "2024-04-15",
    "2024-07-15",
    "2024-10-15",
    "2025-01-15",
    "2025-02-15",
    "2025-03-15",
    "2025-04-15",
    "2025-05-15",
    "2025-06-15",
    "2025-07-15",
    "2025-08-15",
    "2025-09-15",
    "2025-10-15",
    "2025-11-15",
    "2025-12-15",
]

VALID_REVISIONS = {Revision(s) for s in VALID_REVISION_STRS}


def get_client_revision(path_segments: RequestPathSegments) -> Revision:
    revision = Revision(path_segments[0])
    if revision not in VALID_REVISIONS:
        raise InvalidRevision(revision)
    return revision


ClientRevision = Annotated[Revision, Depends(get_client_revision)]
