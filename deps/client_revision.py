from typing import Annotated

from fastapi import Depends

from deps.fastapi_dependencies import RequestPathSegments
from revision import Revision


def get_client_revision(path_segments: RequestPathSegments) -> Revision:
    return Revision(path_segments[0])


ClientRevision = Annotated[Revision, Depends(get_client_revision)]
