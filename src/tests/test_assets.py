import json
from io import BytesIO

import pytest
from PIL import Image

from video_assistant.assets import (
    AssetCandidate,
    AssetRecord,
    _candidate_from_page,
    find_asset,
    save_asset_manifest,
    store_asset_bytes,
    write_asset_manifest,
)


def valid_asset(**overrides):
    values = {
        "asset_id": "asset-" + "a" * 16,
        "title": "Sample local texture",
        "creator": "User-provided",
        "source_page": "https://example.org/source",
        "direct_source": "https://example.org/texture.png",
        "license_name": "CC BY 4.0",
        "license_url": "https://creativecommons.org/licenses/by/4.0/",
        "retrieved_at": "2026-12-24T00:00:00Z",
        "local_filename": "asset-aaaaaaaaaaaaaaaa.png",
        "sha256": "A" * 64,
    }
    values.update(overrides)
    return values


def test_asset_license_uses_exact_allowlisted_name_and_url():
    asset = AssetRecord.model_validate(valid_asset())
    assert asset.attribution_required is True
    assert asset.sha256 == "a" * 64

    with pytest.raises(ValueError, match="exactly match"):
        AssetRecord.model_validate(
            valid_asset(
                license_name="Creative Commons Attribution 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/",
            )
        )
    with pytest.raises(ValueError, match="exactly match"):
        AssetRecord.model_validate(
            valid_asset(license_url="https://example.org/CC-BY-4.0")
        )

    adobe_asset = AssetRecord.model_validate(
        valid_asset(
            license_name="Adobe Stock Standard License",
            license_url="https://stock.adobe.com/license-terms",
            source_page="https://stock.adobe.com/images/example/123",
        )
    )
    assert adobe_asset.attribution_required is False
    with pytest.raises(ValueError, match="exactly match"):
        AssetRecord.model_validate(
            valid_asset(
                license_name="Adobe Stock Standard License",
                license_url="https://stock.adobe.com/terms",
            )
        )
    with pytest.raises(ValueError, match="Adobe Stock source page"):
        AssetRecord.model_validate(
            valid_asset(
                license_name="Adobe Stock Standard License",
                license_url="https://stock.adobe.com/license-terms",
                source_page="https://example.org/not-adobe-stock",
            )
        )


def test_commons_metadata_cannot_claim_adobe_stock_license():
    page = {
        "title": "File:licensed-art.png",
        "imageinfo": [
            {
                "url": "https://upload.wikimedia.org/wikipedia/commons/licensed-art.png",
                "extmetadata": {
                    "LicenseShortName": {"value": "Adobe Stock Standard License"},
                    "LicenseUrl": {"value": "https://stock.adobe.com/license-terms"},
                    "Artist": {"value": "A creator"},
                },
            }
        ],
    }
    assert _candidate_from_page(page) is None


def test_asset_manifest_preserves_required_provenance_fields(tmp_path):
    asset = AssetRecord.model_validate(valid_asset())
    manifest = write_asset_manifest(tmp_path / "asset_manifest.json", [asset])
    stored = json.loads(manifest.read_text(encoding="utf-8"))
    assert stored == [asset.model_dump(mode="json")]
    assert {
        "title",
        "creator",
        "source_page",
        "direct_source",
        "license_name",
        "license_url",
        "retrieved_at",
        "local_filename",
        "sha256",
    }.issubset(stored[0])


def test_imported_image_is_hashed_and_manifest_can_verify_it(tmp_path):
    buffer = BytesIO()
    Image.new("RGB", (2, 2), "#29405a").save(buffer, format="PNG")
    candidate = AssetCandidate(
        title="Original test image",
        creator="Test creator",
        source_page="https://example.org/source",
        direct_source="https://example.org/image.png",
        license_name="CC0 1.0",
        license_url="https://creativecommons.org/publicdomain/zero/1.0/",
    )
    record = store_asset_bytes(buffer.getvalue(), candidate, tmp_path)
    save_asset_manifest(tmp_path, record)
    stored_record, stored_path = find_asset(tmp_path, record.asset_id)
    assert stored_record.sha256 == record.sha256
    assert stored_path.is_file()
    assert stored_record.retrieved_at is not None
    assert stored_record.local_filename == stored_path.name


def test_adobe_stock_import_records_the_exact_standard_license(tmp_path):
    buffer = BytesIO()
    Image.new("RGB", (2, 2), "#29405a").save(buffer, format="PNG")
    candidate = AssetCandidate(
        title="Licensed vector",
        creator="Adobe Stock contributor",
        source_page="https://stock.adobe.com/images/example/123",
        direct_source="https://stock.adobe.com/images/example/123",
        license_name="Adobe Stock Standard License",
        license_url="https://stock.adobe.com/license-terms",
    )
    record = store_asset_bytes(buffer.getvalue(), candidate, tmp_path)
    assert record.license_name == "Adobe Stock Standard License"
    assert record.attribution_required is False
    assert record.sha256
