"""Automatic retry of images the portal truncates behind an HTTP 200."""

from __future__ import annotations

import threading
from pathlib import Path

import pytest
import responses

from antenati import Downloader, ProgressBar
from antenati import downloader as downloader_module
from antenati.downloader import TRUNCATED_IMAGE_ATTEMPTS, DownloadLimits
from antenati.errors import ImageValidationError, TruncatedImageError
from antenati.image import validate_image_bytes
from tests.conftest import GALLERY_URL, TINY_JPEG

IMAGE_URL = 'https://iiif-antenati.cultura.gov.it/iiif/img1/full/pct:100/0/default.jpg'
# The exact 20-byte body served by the portal: SOI plus the JFIF segment.
JFIF_HEADER_ONLY = bytes.fromhex('ffd8ffe000104a46494600010100000100010000')
FIRST_BLOCK_ONLY = JFIF_HEADER_ONLY.ljust(8192, b'\x01')


def _null_progress() -> ProgressBar:
    return ProgressBar(set_total=lambda _t: None, update=lambda: None)


def _add(mocked_http, *bodies: bytes) -> None:
    for body in bodies:
        mocked_http.add(responses.GET, IMAGE_URL, body=body, status=200, content_type='image/jpeg')


def _image_calls(mocked_http) -> int:
    return sum(1 for call in mocked_http.calls if call.request.url == IMAGE_URL)


@pytest.fixture
def delays(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record the backoff delays instead of sleeping."""
    recorded: list[float] = []

    def record(delay: float, _cancel: threading.Event) -> None:
        recorded.append(delay)

    monkeypatch.setattr(downloader_module, '_wait_before_retry', record)
    return recorded


def _single_page(tmp_path: Path, limits: DownloadLimits | None = None) -> Downloader:
    dl = Downloader(GALLERY_URL, first=0, last=1, limits=limits)
    dl.check_dir(parentdir=str(tmp_path), interactive=False)
    return dl


@pytest.mark.parametrize('body', [b'', JFIF_HEADER_ONLY, FIRST_BLOCK_ONLY], ids=['empty', 'header', 'first-block'])
def test_truncated_payload_has_a_dedicated_error(body: bytes) -> None:
    with pytest.raises(TruncatedImageError, match=f'{len(body)} bytes'):
        validate_image_bytes('image/jpeg', body)


def test_garbage_payload_is_not_classified_as_truncated() -> None:
    with pytest.raises(ImageValidationError) as exc_info:
        validate_image_bytes('image/jpeg', b'not-a-jpeg')
    assert not isinstance(exc_info.value, TruncatedImageError)


def test_truncated_responses_are_retried_until_complete(mocked_http, delays: list[float], tmp_path: Path) -> None:
    _add(mocked_http, b'', JFIF_HEADER_ONLY, FIRST_BLOCK_ONLY, TINY_JPEG)
    dl = _single_page(tmp_path)
    report = dl.run(n_workers=1, size=0, progress=_null_progress())
    assert report.successful
    assert report.attempted == report.completed == 1
    assert report.bytes_written == len(TINY_JPEG)
    assert (dl.dirname / '0001.jpg').read_bytes() == TINY_JPEG
    assert not list(dl.dirname.glob('*.tmp'))
    assert delays == [0.5, 1.0, 2.0]


def test_retries_are_bounded_and_reported(mocked_http, delays: list[float], tmp_path: Path) -> None:
    _add(mocked_http, b'')
    dl = _single_page(tmp_path)
    report = dl.run(n_workers=1, size=0, progress=_null_progress())
    assert _image_calls(mocked_http) == TRUNCATED_IMAGE_ATTEMPTS
    assert len(delays) == TRUNCATED_IMAGE_ATTEMPTS - 1
    assert max(delays) == 4.0
    assert len(report.failed) == 1
    assert 'truncated' in report.failed[0].reason
    assert f'{TRUNCATED_IMAGE_ATTEMPTS} attempts' in report.failed[0].reason
    assert not list(dl.dirname.glob('*.jpg'))


def test_other_invalid_images_are_not_retried(mocked_http, delays: list[float], tmp_path: Path) -> None:
    _add(mocked_http, b'not-a-jpeg')
    report = _single_page(tmp_path).run(n_workers=1, size=0, progress=_null_progress())
    assert len(report.failed) == 1
    assert _image_calls(mocked_http) == 1
    assert delays == []


def test_truncated_attempts_do_not_consume_the_byte_budget(mocked_http, delays: list[float], tmp_path: Path) -> None:
    _add(mocked_http, FIRST_BLOCK_ONLY, FIRST_BLOCK_ONLY, TINY_JPEG)
    dl = _single_page(tmp_path, DownloadLimits(max_total_bytes=len(FIRST_BLOCK_ONLY)))
    assert dl.run(n_workers=1, size=0, progress=_null_progress()).successful


def test_cancel_interrupts_the_backoff(mocked_http, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A cancel during the wait stops the page without another request."""
    monkeypatch.setattr(downloader_module, '_TRUNCATED_BACKOFF_SECONDS', 60.0)
    monkeypatch.setattr(downloader_module, '_TRUNCATED_BACKOFF_MAX_SECONDS', 60.0)
    cancel = threading.Event()
    timer = threading.Timer(0.2, cancel.set)

    def truncated(_request):
        timer.start()
        return 200, {}, b''

    mocked_http.add_callback(responses.GET, IMAGE_URL, callback=truncated, content_type='image/jpeg')
    report = _single_page(tmp_path).run(n_workers=1, size=0, progress=_null_progress(), cancel=cancel)
    timer.join()
    assert report.cancelled
    assert not report.failed
    assert _image_calls(mocked_http) == 1


def test_keyboard_interrupt_stops_pending_retries(mocked_http, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Ctrl-C must not wait for the whole backoff even without a caller-owned event."""
    monkeypatch.setattr(downloader_module, '_TRUNCATED_BACKOFF_SECONDS', 60.0)
    monkeypatch.setattr(downloader_module, '_TRUNCATED_BACKOFF_MAX_SECONDS', 60.0)
    _add(mocked_http, b'')

    def interrupted(*_args, **_kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(downloader_module, 'wait', interrupted)
    dl = _single_page(tmp_path)
    with pytest.raises(KeyboardInterrupt):
        dl.run(n_workers=1, size=0, progress=_null_progress())
    assert _image_calls(mocked_http) <= 1
