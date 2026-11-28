import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.uploads import compare_to_reference, read_attached, uploaded_path


USER = "6b0ad9a08120df5b17690643"
CONVERSATION = "29dfc900-965f-522f-a475-e58c61b085ba"


class Collection:
    def __init__(self, value):
        self.value = value

    def find_one(self, query, projection, sort):
        return self.value

    def find(self, query, projection):
        return self.value


class Database:
    def __init__(self, message, files):
        self.messages = Collection(message)
        self.files = Collection(files)


class UploadTests(unittest.TestCase):
    def test_resolves_only_owner_path_and_original_file_id(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / USER
            folder.mkdir()
            path = folder / "file-1__upload.bin"
            path.write_bytes(b"sample")
            record = {"source": "local", "file_id": "file-1", "filepath": f"/uploads/{USER}/file-1__upload.bin"}
            self.assertEqual(uploaded_path(record, USER, root), path)
            with self.assertRaises(ValueError):
                uploaded_path({**record, "filepath": f"/uploads/{USER}/file-2__upload.bin"}, USER, root)
            with self.assertRaises(ValueError):
                uploaded_path({**record, "filepath": f"/uploads/other/file-1__upload.bin"}, USER, root)

    def test_reads_attached_pair_and_keeps_original_names(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            folder = root / USER
            folder.mkdir()
            (folder / "xlsx-id__tmp").write_bytes(b"xlsx")
            (folder / "docx-id__tmp").write_bytes(b"docx")
            files = [
                {"source": "local", "file_id": file_id, "filepath": f"/uploads/{USER}/{file_id}__tmp", "filename": name}
                for file_id, name in (
                    ("xlsx-id", "Cliente Novo - todos os KPIs.xlsx"),
                    ("docx-id", "Cliente Novo_Performance_Detailed_AllResults_English.docx"),
                )
            ]
            db = Database({"files": [{"file_id": "xlsx-id"}, {"file_id": "docx-id"}]}, files)
            kpis = {"source_file": "tmp", "kpis": [{"source": {"file": "tmp", "row": 21}}]}
            details = [{"source": {"file": "tmp", "paragraph": 42}}]
            overview = {"source_file": "tmp"}
            with patch("backend.uploads.read_kpis", return_value=kpis), patch("backend.uploads.read_details", return_value=details), patch("backend.uploads.read_overview", return_value=overview):
                result = read_attached(db, USER, CONVERSATION, root)
            self.assertEqual(result["client"], "Novo")
            self.assertEqual(result["kpis"]["kpis"][0]["source"]["file"], files[0]["filename"])
            self.assertEqual(result["details"][0]["source"]["file"], files[1]["filename"])
            with self.assertRaises(ValueError):
                read_attached(db, "invalid", CONVERSATION, root)

    def test_compares_status_without_merging_upload_into_reference(self):
        original = {"source_file": "old.xlsx", "kpis": [{"category": "Performance", "name": "Disk", "result": "Passed", "source": {"row": 5}}]}
        incoming = {"source_file": "new.xlsx", "kpis": [{"category": "Performance", "name": "Disk", "result": "Error", "source": {"row": 21}}]}
        comparison = compare_to_reference(incoming, original)
        self.assertEqual(comparison["changed_status_count"], 1)
        self.assertEqual(comparison["changed_status_examples"][0]["uploaded_row"], 21)


if __name__ == "__main__":
    unittest.main()
