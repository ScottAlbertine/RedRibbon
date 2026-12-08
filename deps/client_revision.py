from typing import Annotated

from fastapi import Depends, HTTPException, Header

from revision import Revision


def ClientRevision(minimum: str | None = None) -> Annotated[type[Revision], Depends]:
    minimum_rev = Revision(minimum) if minimum else None

    def _parse_revision_header(revision: str = Header()) -> Revision:
        rev = Revision(revision)
        if minimum_rev and rev < minimum_rev:
            raise HTTPException(status_code=404)
        return rev

    return Annotated[Revision, Depends(_parse_revision_header)]
