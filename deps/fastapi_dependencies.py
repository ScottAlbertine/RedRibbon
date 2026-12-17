"""These are dependencies that I wish FastAPI provided out of the box."""
from typing import Annotated, Any

from fastapi import Depends, Request


def get_path_params(request: Request) -> dict[str, Any]:
    return request.path_params


PathParams = Annotated[dict[str, Any], Depends(get_path_params)]
