import os
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile


def compressed_path(path: str) -> str:
    return f"{path}.zip"


def ensure_zip(path: str) -> str:
    """Create a reusable ZIP atomically, without loading the file into memory."""
    archive = compressed_path(path)
    if os.path.isfile(archive) and os.path.getmtime(archive) >= os.path.getmtime(path):
        return archive

    directory = os.path.dirname(path) or "."
    fd, temporary = tempfile.mkstemp(prefix=".download-", suffix=".tmp", dir=directory)
    os.close(fd)
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED, compresslevel=1, allowZip64=True) as output:
            output.write(path, arcname=os.path.basename(path))
        os.replace(temporary, archive)
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)
    return archive
