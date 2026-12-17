from typing import Annotated

from fastapi import Depends

from constants import REQUESTED_REVISION_PARAM
from deps.fastapi_dependencies import PathParams
from revision import Revision


def get_client_revision(path_params: PathParams) -> Revision:
    """The revision requested in the path, as recorded by the matched
    :class:`~route.RevisionAPIRoute`.

    The route records the requested revision in the request's path params
    (under :data:`~constants.REQUESTED_REVISION_PARAM`), rather than the segments
    being read from the path directly, so that this works unchanged when the
    router was included with a prefix. Only available on endpoints registered
    with a :class:`~router.RevisionRouter`.
    """
    return Revision(path_params[REQUESTED_REVISION_PARAM])


ClientRevision = Annotated[Revision, Depends(get_client_revision)]
