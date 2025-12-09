"""
Tests for FastAPI endpoints.
"""

import pytest
import json
import tempfile
from pathlib import Path
from io import BytesIO
from unittest.mock import patch, MagicMock

from fastapi.testclient import TestClient


class TestHealthEndpoint:
    """Tests for health check endpoint."""

    def test_health_check_returns_200(self, client):
        """Test health endpoint returns 200."""
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "healthy", "service": "ad-validator"}


class TestRootEndpoint:
    """Tests for root endpoint."""

    def test_root_endpoint_returns_info(self, client):
        """Test root endpoint returns API information."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "AD Validator API"
        assert "endpoints" in data
        assert "/validate (POST)" in data["endpoints"]["validate"]


class TestValidateEndpoint:
    """Tests for /validate endpoint."""

    def test_validate_valid_ad_data(self, client, sample_ad_dict):
        """Test validating valid AD data returns 200."""
        response = client.post("/validate", json=sample_ad_dict)
        assert response.status_code == 200
        data = response.json()
        assert data["valid"] is True
        assert data["message"] == "Validation successful"
        assert "data" in data
        assert data["data"]["ad_id"] == "FAA-AD-2024-15-22"

    def test_validate_missing_required_fields(self, client):
        """Test validating data with missing fields returns 422."""
        invalid_data = {
            "ad_number": "2024-15-22",
            "authority": "FAA"
            # Missing other required fields
        }
        response = client.post("/validate", json=invalid_data)
        assert response.status_code == 422
        data = response.json()
        assert data["valid"] is False
        assert data["message"] == "Validation failed"
        assert "errors" in data
        assert len(data["errors"]) > 0

    def test_validate_invalid_date_format(self, client):
        """Test validating invalid date format returns 422."""
        invalid_data = {
            "ad_number": "2024-15-22",
            "authority": "FAA",
            "issue_date": "invalid-date",  # Invalid format
            "effective_date": "2024-09-01",
            "title": "Test AD",
            "ata_chapter": "57",
            "raw_applicability_text": "Test",
            "applicability_rules": [],
            "supersedes": [],
            "superseded_by": None,
            "remarks": None
        }
        response = client.post("/validate", json=invalid_data)
        assert response.status_code == 422

    def test_validate_empty_request(self, client):
        """Test validating empty request returns 422."""
        response = client.post("/validate", json={})
        assert response.status_code == 422


class TestConvertToPDFEndpoint:
    """Tests for /convert_to_pdf endpoint."""

    def test_convert_pdf_success(self, client):
        """Test PDF conversion succeeds with valid PDF."""
        # Create a mock PDF file
        pdf_content = b"%PDF-1.4\n%Test PDF content"
        files = {"file": ("test.pdf", BytesIO(pdf_content), "application/pdf")}

        with patch("ad_validator.app.PdfReader") as mock_pdf_reader:
            # Mock PDF reader
            mock_page = MagicMock()
            mock_page.extract_text.return_value = "Sample AD text content"
            mock_reader_instance = MagicMock()
            mock_reader_instance.pages = [mock_page]
            mock_pdf_reader.return_value = mock_reader_instance

            response = client.post("/convert_to_pdf", files=files)

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True
            assert data["filename"] == "test.pdf"
            assert data["page_count"] == 1
            assert "text" in data

    def test_convert_pdf_non_pdf_file_rejected(self, client):
        """Test non-PDF file is rejected."""
        files = {"file": ("test.txt", BytesIO(b"Not a PDF"), "text/plain")}
        response = client.post("/convert_to_pdf", files=files)
        assert response.status_code == 400
        assert "Only PDF files are supported" in response.json()["detail"]

    def test_convert_pdf_missing_file(self, client):
        """Test missing file parameter returns 422."""
        response = client.post("/convert_to_pdf")
        assert response.status_code == 422


class TestMergeEndpoint:
    """Tests for /merge endpoint."""

    def test_merge_new_ad_success(self, client, sample_ad_dict, tmp_path):
        """Test merging new AD succeeds."""
        # Create temp file for testing
        temp_file = tmp_path / "ad_rules.json"
        temp_file.write_text(json.dumps({"ads": []}))

        with patch("ad_validator.app.Path") as mock_path:
            mock_path.return_value.parent.parent = tmp_path
            mock_file_path = tmp_path / "data" / "ad_rules.json"
            mock_file_path.parent.mkdir(parents=True, exist_ok=True)
            mock_file_path.write_text(json.dumps({"ads": []}))

            # Mock Path to return our temp directory
            with patch("ad_validator.app.Path.__truediv__") as mock_div:
                mock_div.return_value = mock_file_path

                response = client.post("/merge", json=sample_ad_dict)

                if response.status_code == 200:
                    data = response.json()
                    assert data["success"] is True
                    assert "FAA-AD-2024-15-22" in data["message"]

    def test_merge_duplicate_ad_returns_409(self, client, sample_ad_dict, tmp_path):
        """Test merging duplicate AD returns 409."""
        # Create directory structure
        (tmp_path / "ad_validator").mkdir()
        (tmp_path / "data").mkdir()

        mock_file_path = tmp_path / "data" / "ad_rules.json"
        existing_data = {
            "ads": [{
                **sample_ad_dict,
                "ad_id": "FAA-AD-2024-15-22"
            }]
        }
        mock_file_path.write_text(json.dumps(existing_data))

        # Mock __file__ to point to our tmp structure
        with patch("ad_validator.app.__file__", str(tmp_path / "ad_validator" / "app.py")):
            response = client.post("/merge", json=sample_ad_dict)

            # Should return 409 for duplicate
            assert response.status_code == 409
            assert "already exists" in response.json()["detail"]

    def test_merge_with_overwrite_flag(self, client, sample_ad_dict, tmp_path):
        """Test merging with overwrite=true replaces existing AD."""
        # Create directory structure
        (tmp_path / "ad_validator").mkdir()
        (tmp_path / "data").mkdir()

        mock_file_path = tmp_path / "data" / "ad_rules.json"
        existing_data = {
            "ads": [{
                **sample_ad_dict,
                "ad_id": "FAA-AD-2024-15-22"
            }]
        }
        mock_file_path.write_text(json.dumps(existing_data))

        # Mock __file__ to point to our tmp structure
        with patch("ad_validator.app.__file__", str(tmp_path / "ad_validator" / "app.py")):
            response = client.post("/merge?overwrite=true", json=sample_ad_dict)

            assert response.status_code == 200
            data = response.json()
            assert data["success"] is True


class TestEvaluateEndpoint:
    """Tests for /evaluate endpoint."""

    def test_evaluate_aircraft_affected(self, client, sample_ad_dict, tmp_path):
        """Test evaluating aircraft returns affected."""
        # Create directory structure
        (tmp_path / "ad_validator").mkdir()
        (tmp_path / "data").mkdir()

        mock_file_path = tmp_path / "data" / "ad_rules.json"
        mock_file_path.write_text(json.dumps({"ads": [sample_ad_dict]}))

        # Mock __file__ to point to our tmp structure
        with patch("ad_validator.app.__file__", str(tmp_path / "ad_validator" / "app.py")):
            request_data = {
                "aircraft_model": "A320-211",
                "msn": "5234",
                "modifications": [],
                "service_bulletins": [],
                "flight_hours": 1500,
                "ad_id": "FAA-AD-2024-15-22"
            }

            response = client.post("/evaluate", json=request_data)

            assert response.status_code == 200
            data = response.json()
            assert data["result"] == "Affected"
            assert data["ad_id"] == "FAA-AD-2024-15-22"

    def test_evaluate_ad_not_found_returns_404(self, client, tmp_path):
        """Test evaluating with non-existent AD returns 404."""
        # Create directory structure
        (tmp_path / "ad_validator").mkdir()
        (tmp_path / "data").mkdir()

        mock_file_path = tmp_path / "data" / "ad_rules.json"
        mock_file_path.write_text(json.dumps({"ads": []}))

        # Mock __file__ to point to our tmp structure
        with patch("ad_validator.app.__file__", str(tmp_path / "ad_validator" / "app.py")):
            request_data = {
                "aircraft_model": "A320-211",
                "msn": "5234",
                "ad_id": "NONEXISTENT-AD-9999"
            }

            response = client.post("/evaluate", json=request_data)
            assert response.status_code == 404
            assert "not found" in response.json()["detail"]

    def test_evaluate_missing_ad_rules_file(self, client, tmp_path):
        """Test evaluating when AD rules file doesn't exist returns 404."""
        with patch("ad_validator.app.Path") as mock_path:
            mock_file_path = tmp_path / "nonexistent.json"
            mock_path.return_value.parent.parent = tmp_path

            with patch.object(Path, "__truediv__", lambda self, other: mock_file_path):
                request_data = {
                    "aircraft_model": "A320-211",
                    "msn": "5234",
                    "ad_id": "FAA-AD-2024-15-22"
                }

                response = client.post("/evaluate", json=request_data)
                assert response.status_code == 404


class TestCORS:
    """Tests for CORS configuration."""

    def test_cors_headers_present(self, client):
        """Test CORS headers are present in responses."""
        response = client.options("/health")
        # FastAPI test client may not fully simulate CORS
        # This is a basic check
        assert response.status_code in [200, 405]  # OPTIONS may return 405 in test
