"""These are dependencies that I wish FastAPI provided out of the box."""
from typing import Annotated

from fastapi import Depends, Request
from starlette.datastructures import URL


def get_request_path(url: RequestURL) -> str:
    return url.path


def get_request_path_segments(path: RequestPath) -> list[str]:
    # the path always starts with "/", omit the empty first segment that .split()
    # produces
    return path.split("/")[1:]


def get_request_url(request: Request) -> URL:
    return request.url


RequestPath = Annotated[str, Depends(get_request_path)]
RequestPathSegments = Annotated[list[str], Depends(get_request_path_segments)]
RequestURL = Annotated[URL, Depends(get_request_url)]
