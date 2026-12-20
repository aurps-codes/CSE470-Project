"""Checking and saving uploaded files. Shared by course verification (F4) and homework (F2).

Files are saved in config.UPLOAD_DIR under a random name, and the database keeps
{"stored_name": ..., "original_name": ...} for each of them.
"""

import os
import uuid

from app import config
from app.exceptions import AppError


def read_and_check_files(files):
    """Check every uploaded file and return a list of (original_name, extension, bytes).
    Returns an empty list when no file was chosen; the caller decides if that is allowed."""
    # Browsers send one empty part when no file is chosen, so skip those
    files = [f for f in files if f.filename]

    if len(files) > config.MAX_FILES_PER_REQUEST:
        raise AppError(f"You can upload at most {config.MAX_FILES_PER_REQUEST} files.", 400)

    max_bytes = config.MAX_FILE_MB * 1024 * 1024
    checked = []

    for file in files:
        extension = os.path.splitext(file.filename)[1].lower()
        if extension not in config.ALLOWED_FILE_EXTENSIONS:
            raise AppError("Only PDF, PNG and JPG files are allowed.", 400)

        content = file.file.read(max_bytes + 1)   # read one extra byte to detect "too big"
        if len(content) > max_bytes:
            raise AppError(f"Each file must be {config.MAX_FILE_MB} MB or smaller.", 400)
        if len(content) == 0:
            raise AppError(f"'{file.filename}' is empty.", 400)

        checked.append((file.filename, extension, content))

    return checked


def save_files(checked_files):
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    saved = []

    for original_name, extension, content in checked_files:
        # A random name stops two files with the same name from overwriting each other
        # and stops a bad file name like "../../x.py" from escaping the uploads folder
        stored_name = uuid.uuid4().hex + extension
        with open(os.path.join(config.UPLOAD_DIR, stored_name), "wb") as output:
            output.write(content)
        saved.append({"stored_name": stored_name, "original_name": original_name})

    return saved


def delete_files(saved_files):
    # Used when homework is deleted or a student replaces their files
    for file in saved_files:
        try:
            os.remove(os.path.join(config.UPLOAD_DIR, file["stored_name"]))
        except OSError:
            pass   # already gone, nothing to do


def find_in(saved_files, stored_name):
    """Return (path, original_name) if stored_name is one of saved_files, otherwise None.
    Only names saved in the database are served, so nobody can ask for any file on the disk."""
    for file in saved_files:
        if file["stored_name"] == stored_name:
            return os.path.join(config.UPLOAD_DIR, stored_name), file["original_name"]
    return None
