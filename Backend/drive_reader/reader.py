import io
import logging
import os
from pathlib import Path

from dotenv import load_dotenv
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

load_dotenv()

logger = logging.getLogger(__name__)

SCOPES = ["https://www.googleapis.com/auth/drive.readonly"]

GOOGLE_WORKSPACE_PREFIX = "application/vnd.google-apps."

# Google Workspace native types must be exported; get_media does not work for them.
GOOGLE_EXPORT_MAP = {
    "application/vnd.google-apps.document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".docx",
    ),
    "application/vnd.google-apps.spreadsheet": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
    "application/vnd.google-apps.presentation": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".pptx",
    ),
}

SUPPORTED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
    "text/csv",
    "text/markdown",
}


class DriveReaderError(Exception):
    """Raised when Google Drive operations fail."""


class UnsupportedFileTypeError(DriveReaderError):
    """Raised when the file type cannot be parsed for text."""


class DriveReader:
    def __init__(self):
        self.service = self._authenticate()

    def _authenticate(self):
        creds = None
        token_path = os.getenv("GOOGLE_TOKEN_PATH", "./config/token.json")
        creds_path = os.getenv("GOOGLE_CREDENTIALS_PATH", "./config/credentials.json")

        if not Path(creds_path).exists():
            raise DriveReaderError(
                f"Google credentials file not found at {creds_path}. "
                "Place your OAuth client JSON in config/credentials.json."
            )

        if Path(token_path).exists():
            creds = Credentials.from_authorized_user_file(token_path, SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(creds_path, SCOPES)
                creds = flow.run_local_server(port=0)

            Path(token_path).parent.mkdir(parents=True, exist_ok=True)
            with open(token_path, "w", encoding="utf-8") as token_file:
                token_file.write(creds.to_json())

        return build("drive", "v3", credentials=creds)

    def list_root_files(self, page_size: int = 50):
        """List non-trashed files in the user's Drive root folder."""
        try:
            response = (
                self.service.files()
                .list(
                    q="'root' in parents and trashed = false",
                    pageSize=page_size,
                    fields="nextPageToken, files(id, name, mimeType, modifiedTime, size)",
                    orderBy="modifiedTime desc",
                )
                .execute()
            )
        except HttpError as exc:
            logger.exception("Failed to list Drive files")
            raise DriveReaderError(f"Google Drive API error: {exc}") from exc

        files = []
        for item in response.get("files", []):
            files.append(
                {
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "mime_type": item.get("mimeType"),
                    "modified_time": item.get("modifiedTime"),
                    "size": item.get("size"),
                }
            )
        return files

    def read(self, file_id: str):
        """Download a Drive file by ID and extract plain text."""
        if not file_id or not str(file_id).strip():
            raise DriveReaderError("file_id is required")

        meta = self._get_meta(file_id.strip())
        source_mime = meta["mime_type"]
        if self._is_google_workspace_mime(source_mime):
            logger.info(
                "Google Workspace file '%s' (%s) will be exported before extraction",
                meta["name"],
                source_mime,
            )
        raw_bytes, mime_type = self._download(file_id.strip(), source_mime)
        text = self._extract(raw_bytes, mime_type, meta["name"])

        if not text or not text.strip():
            raise DriveReaderError(
                f"No text could be extracted from file '{meta['name']}'."
            )

        return {"meta": meta, "text": text.strip()}

    def _get_meta(self, file_id: str):
        try:
            file_resource = (
                self.service.files()
                .get(fileId=file_id, fields="id,name,mimeType,size")
                .execute()
            )
        except HttpError as exc:
            if exc.resp.status == 404:
                raise DriveReaderError(f"File not found: {file_id}") from exc
            logger.exception("Failed to fetch file metadata")
            raise DriveReaderError(f"Google Drive API error: {exc}") from exc

        return {
            "id": file_resource.get("id"),
            "name": file_resource.get("name"),
            "mime_type": file_resource.get("mimeType"),
            "size": file_resource.get("size"),
        }

    def _normalize_mime(self, mime_type: str | None) -> str:
        return (mime_type or "").strip().lower()

    def _is_google_workspace_mime(self, mime_type: str | None) -> bool:
        return self._normalize_mime(mime_type).startswith(GOOGLE_WORKSPACE_PREFIX)

    def _requires_export(self, mime_type: str | None) -> bool:
        return self._normalize_mime(mime_type) in GOOGLE_EXPORT_MAP

    def _get_export_mime(self, google_mime: str) -> str:
        export_mime, _ = GOOGLE_EXPORT_MAP[self._normalize_mime(google_mime)]
        return export_mime

    def _download(self, file_id: str, mime_type: str):
        normalized_mime = self._normalize_mime(mime_type)

        try:
            if self._requires_export(mime_type):
                export_mime = self._get_export_mime(normalized_mime)
                logger.debug(
                    "Exporting Google Workspace file %s as %s",
                    file_id,
                    export_mime,
                )
                request = self.service.files().export_media(
                    fileId=file_id,
                    mimeType=export_mime,
                )
                return self._do_download(request), export_mime

            if self._is_google_workspace_mime(normalized_mime):
                raise UnsupportedFileTypeError(
                    f"Google Workspace type '{mime_type}' cannot be downloaded. "
                    "Supported exports: Google Docs, Sheets, and Slides."
                )

            request = self.service.files().get_media(fileId=file_id)
            return self._do_download(request), mime_type
        except HttpError as exc:
            logger.exception("Failed to download file")
            raise DriveReaderError(f"Failed to download file: {exc}") from exc

    def _do_download(self, request):
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buffer.getvalue()

    def _extract(self, raw_bytes: bytes, mime_type: str, file_name: str):
        mime = (mime_type or "").lower()
        extension = Path(file_name or "").suffix.lower()

        if mime == "application/pdf" or extension == ".pdf":
            return self._pdf(raw_bytes)
        if "wordprocessingml" in mime or extension == ".docx":
            return self._docx(raw_bytes)
        if "spreadsheetml" in mime or extension in {".xlsx", ".xlsm"}:
            return self._xlsx(raw_bytes)
        if "presentationml" in mime or extension == ".pptx":
            return self._pptx(raw_bytes)
        if mime.startswith("text/") or extension in {".txt", ".md", ".csv", ".log"}:
            return raw_bytes.decode("utf-8", errors="replace")

        google_export_targets = {export[0] for export in GOOGLE_EXPORT_MAP.values()}
        if mime in google_export_targets:
            if "wordprocessingml" in mime:
                return self._docx(raw_bytes)
            if "spreadsheetml" in mime:
                return self._xlsx(raw_bytes)
            if "presentationml" in mime:
                return self._pptx(raw_bytes)

        raise UnsupportedFileTypeError(
            f"Unsupported file type '{mime_type}' for file '{file_name}'."
        )

    def _pdf(self, raw_bytes: bytes):
        import PyPDF2

        reader = PyPDF2.PdfReader(io.BytesIO(raw_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages)

    def _docx(self, raw_bytes: bytes):
        from docx import Document

        document = Document(io.BytesIO(raw_bytes))
        paragraphs = [paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()]
        return "\n".join(paragraphs)

    def _xlsx(self, raw_bytes: bytes):
        import openpyxl

        workbook = openpyxl.load_workbook(
            io.BytesIO(raw_bytes), read_only=True, data_only=True
        )
        rows = []
        for worksheet in workbook.worksheets:
            for row in worksheet.iter_rows(values_only=True):
                cells = [str(cell) for cell in row if cell is not None and str(cell).strip()]
                if cells:
                    rows.append(" | ".join(cells))
        return "\n".join(rows)

    def _pptx(self, raw_bytes: bytes):
        from pptx import Presentation

        presentation = Presentation(io.BytesIO(raw_bytes))
        slides = []
        for index, slide in enumerate(presentation.slides, start=1):
            texts = []
            for shape in slide.shapes:
                if hasattr(shape, "text") and shape.text and shape.text.strip():
                    texts.append(shape.text.strip())
            if texts:
                slides.append(f"[Slide {index}]\n" + "\n".join(texts))
        return "\n\n".join(slides)
