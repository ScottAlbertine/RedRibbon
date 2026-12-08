from typing import Annotated

from fastapi import Depends, HTTPException, Header

from revision import Revision


def ClientRevision(minimum: str | None = None, maximum: str | None = None) -> Annotated[type[Revision], Depends]:
    minimum_rev = Revision(minimum) if minimum else None
    maximum_rev = Revision(maximum) if maximum else None

    def _parse_revision_header(revision: str = Header()) -> Revision:
        rev = Revision(revision)
        if minimum_rev and rev < minimum_rev:
            raise HTTPException(status_code=404)
        if maximum_rev and rev > maximum_rev:
            raise HTTPException(status_code=404)
        return rev

    return Annotated[Revision, Depends(_parse_revision_header)]
