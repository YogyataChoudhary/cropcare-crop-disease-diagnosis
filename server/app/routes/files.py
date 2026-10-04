"""GET /files/{name}: uploaded and derived images, owner or officer, token in the header or ?t= (TDD 7.3)."""
import re
import sqlite3

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse

from .. import auth
from .common import AppContext, ApiError, get_conn, get_ctx

router = APIRouter(tags=["files"])
NAME_RE = re.compile(r"^([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(_thumb|_lesion|_cam)?\.jpg$")


@router.get("/files/{name}")
def get_file(name: str, request: Request, t: str | None = None, ctx: AppContext = Depends(get_ctx),
             conn: sqlite3.Connection = Depends(get_conn)):
    user = auth.user_for_token(conn, auth.bearer_token(request) or t)
    if user is None:
        raise ApiError(401, "unauthorised", "Missing or expired token")
    m = NAME_RE.match(name)
    if not m:
        raise ApiError(404, "not_found", "No such file")
    row = conn.execute("SELECT user_id, image_file, thumb_file, lesion_file, cam_file FROM diagnoses WHERE id = ?",
                       (m.group(1),)).fetchone()
    if row is None or name not in (row["image_file"], row["thumb_file"], row["lesion_file"], row["cam_file"]):
        raise ApiError(404, "not_found", "No such file")
    if user["role"] != "officer" and row["user_id"] != user["id"]:
        raise ApiError(403, "forbidden", "Not your image")
    s = ctx.settings
    path = (s.uploads_dir if m.group(2) is None else s.derived_dir) / name
    if not path.exists():
        raise ApiError(404, "not_found", "File missing on disk")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})
