# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""An avatar is decoded when it is put, kept without its metadata, and served to be kept privately.

The image a person puts is decoded, not judged by its first bytes: what is no image is refused and
the avatar it would replace stays; what is kept is reduced and written again without what the
camera wrote in it; the avatar is served for the reader's browser alone (US-3620, #4491, BAC-05).
"""

import asyncio
import threading
import time
from io import BytesIO
from typing import TYPE_CHECKING

import pytest
from avatar_images import JPEG, PNG, TEAL, made, opened, png_saying
from PIL import ExifTags, Image
from PIL.PngImagePlugin import PngInfo
from test_users_personal import avatar_of, installed, person, put, refusal

from waterfall.api import avatars
from waterfall.core.users import personal

if TYPE_CHECKING:
    from realm import TestRealm
    from sqlalchemy import Engine
    from support import ContractClient

    from waterfall.core.users.interface import Avatar
    from waterfall.platform.database import Database


@pytest.fixture
def installation(owner: Engine) -> None:
    """Write the row of the installation, bound to a mebibyte: a photo passes it."""
    installed(owner, avatar_max_bytes=2**20)


def located() -> Image.Exif:
    """Give the EXIF a telephone writes: the position of the photo, and how to turn it."""
    exif = Image.Exif()
    exif[ExifTags.Base.Orientation] = 6
    position = exif.get_ifd(ExifTags.IFD.GPSInfo)
    position[ExifTags.GPS.GPSLatitudeRef] = "N"
    position[ExifTags.GPS.GPSLatitude] = (48.0, 51.0, 24.0)
    return exif


# A content that says it is an image and is none, or not whole: each refused as no image.
NO_IMAGE = [
    pytest.param(b"\xff\xd8\xff<html><script>alert(1)</script></html>", id="jpeg-then-html"),
    pytest.param(b"\x89PNG\r\n\x1a\n<html></html>", id="png-then-html"),
    pytest.param(JPEG[: len(JPEG) // 2], id="truncated-jpeg"),
    pytest.param(PNG[: len(PNG) // 2], id="truncated-png"),
]


@pytest.mark.requirement("WF-ADM-0080-A")
@pytest.mark.parametrize("image", NO_IMAGE)
@pytest.mark.usefixtures("installation")
def test_a_content_with_the_signature_of_an_image_that_does_not_decode_is_refused(
    api: ContractClient, database: Database, realm: TestRealm, image: bytes
) -> None:
    # « Un utilisateur ajoute, remplace et retire son avatar sans intervention d'un
    # administrateur. » : what he puts is decoded, and what is no image leaves his avatar as it
    # was.
    user_id, headers = person(database, realm, avatar=PNG, avatar_media_type="image/png")
    assert refusal(put(api, headers, image, "image/jpeg")) == (
        422,
        "VALIDATION_FAILED",
        [{"pointer": "/body", "code": "VALIDATION_FAILED"}],
    )
    assert avatar_of(database, user_id) == (PNG, "image/png")


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_a_photo_is_served_again_without_its_position_nor_any_metadata(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    photo = made("JPEG", (40, 20), exif=located(), comment=b"Rue de Rivoli", icc_profile=b"profile")
    assert ExifTags.IFD.GPSInfo in opened(photo).getexif()
    user_id, headers = person(database, realm)
    assert put(api, headers, photo, "image/jpeg").status_code == 204
    served = api.get(f"/api/v1/users/{user_id}/avatar", headers=headers)
    image = opened(served.content)
    # Turned as its EXIF said, which it no longer carries.
    assert (served.headers["content-type"], image.format, image.size) == (
        "image/jpeg",
        "JPEG",
        (20, 40),
    )
    assert dict(image.getexif()) == {}
    assert not {"exif", "comment", "icc_profile"} & image.info.keys()
    assert b"Exif" not in served.content
    assert b"Rivoli" not in served.content


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_a_png_is_kept_without_its_texts_and_profile_but_with_its_transparency(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    texts = PngInfo()
    texts.add_text("Location", "48.8566 N, 2.3522 E")
    # Teal, the color of the image, is transparent: a part of its pixels, kept with them.
    image = made(
        "PNG", (8, 8), transparency=TEAL, pnginfo=texts, icc_profile=b"profile", exif=located()
    )
    assert ExifTags.IFD.GPSInfo in opened(image).getexif()
    user_id, headers = person(database, realm)
    assert put(api, headers, image, "image/png").status_code == 204
    kept, media_type = avatar_of(database, user_id)
    assert media_type == "image/png"
    assert kept is not None
    assert b"Location" not in kept
    assert b"eXIf" not in kept
    assert dict(opened(kept).getexif()) == {}
    assert opened(kept).info == {"transparency": TEAL}


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_an_image_is_decoded_out_of_the_loop_of_events(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    on_the_loop: list[bool] = []
    kept_avatar = avatars.kept_avatar

    def watched(image: bytes) -> Avatar | None:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            on_the_loop.append(False)
        else:
            on_the_loop.append(True)
        return kept_avatar(image)

    monkeypatch.setattr(avatars, "kept_avatar", watched)
    _, headers = person(database, realm)
    assert put(api, headers, PNG, "image/png").status_code == 204
    assert on_the_loop == [False]


# An image of a format and a size, and the size it is kept at: its longer side at 512 pixels at
# most, its proportions kept.
REDUCED = [
    pytest.param(("PNG", (1200, 600), (512, 256)), id="png"),
    pytest.param(("JPEG", (600, 1500), (205, 512)), id="jpeg"),
    pytest.param(("PNG", (512, 300), (512, 300)), id="png-at-the-bound"),
]


@pytest.mark.story("US-3620")
@pytest.mark.parametrize("reduced", REDUCED)
@pytest.mark.usefixtures("installation")
def test_a_large_image_is_reduced_to_512_pixels_a_side(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    reduced: tuple[str, tuple[int, int], tuple[int, int]],
) -> None:
    kind, size, kept = reduced
    user_id, headers = person(database, realm)
    assert put(api, headers, made(kind, size), f"image/{kind.lower()}").status_code == 204
    image, _ = avatar_of(database, user_id)
    assert image is not None
    assert (opened(image).format, opened(image).size) == (kind, kept)


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_an_image_whose_header_says_too_many_pixels_is_refused(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Twenty thousand pixels a side, in a few bytes: Pillow refuses it as it opens it.
    user_id, headers = person(database, realm, avatar=PNG, avatar_media_type="image/png")
    assert refusal(put(api, headers, png_saying(20_000, 20_000), "image/png"))[:2] == (
        422,
        "VALIDATION_FAILED",
    )
    assert avatar_of(database, user_id) == (PNG, "image/png")


# An image past the limit, here lowered to a hundred pixels, that of Pillow and that of a PNG: past
# twice Pillow's, Pillow refuses it; past the limit only, it warns, and the service refuses it
# before decoding it.
BEYOND_LIMIT = [
    pytest.param(("PNG", (20, 20)), id="png-past-twice"),
    pytest.param(("PNG", (12, 12)), id="png-past-once"),
    pytest.param(("JPEG", (12, 12)), id="jpeg-past-once"),
]


@pytest.mark.story("US-3620")
@pytest.mark.parametrize("beyond", BEYOND_LIMIT)
@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
@pytest.mark.usefixtures("installation")
def test_an_image_beyond_the_pixel_limit_is_refused_though_it_decodes(
    api: ContractClient,
    database: Database,
    realm: TestRealm,
    monkeypatch: pytest.MonkeyPatch,
    beyond: tuple[str, tuple[int, int]],
) -> None:
    kind, size = beyond
    media_type = f"image/{kind.lower()}"
    # The warning, an error under the tests, is let through as the service sees it.
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)
    monkeypatch.setattr(personal, "MOST_PNG_PIXELS", 100)
    user_id, headers = person(database, realm, avatar=PNG, avatar_media_type="image/png")
    assert refusal(put(api, headers, made(kind, size), media_type))[:2] == (
        422,
        "VALIDATION_FAILED",
    )
    assert avatar_of(database, user_id) == (PNG, "image/png")
    # Within the limit, the same kind of image is kept.
    assert put(api, headers, made(kind, (10, 10)), media_type).status_code == 204


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_an_avatar_is_served_to_be_kept_privately(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    user_id, headers = person(database, realm)
    assert put(api, headers, JPEG, "image/jpeg").status_code == 204
    served = api.get(f"/api/v1/users/{user_id}/avatar", headers=headers)
    assert (served.status_code, served.headers["cache-control"], served.content) == (
        200,
        "private",
        JPEG,
    )


@pytest.mark.story("US-3620")
@pytest.mark.usefixtures("installation")
def test_an_avatar_put_before_is_served_as_it_was(
    api: ContractClient, database: Database, realm: TestRealm
) -> None:
    # Kept before the avatar was decoded: no migration rewrites it.
    former = made("PNG", (900, 900))
    user_id, headers = person(database, realm, avatar=former, avatar_media_type="image/png")
    served = api.get(f"/api/v1/users/{user_id}/avatar", headers=headers)
    assert (served.status_code, served.content) == (200, former)


def grey(kind: str, size: tuple[int, int]) -> bytes:
    """Write an image of one grey, which a few bytes hold whatever its size."""
    image = BytesIO()
    Image.new("L" if kind == "JPEG" else "1", size).save(image, kind)
    return image.getvalue()


@pytest.mark.story("US-3620")
def test_a_png_of_the_most_pixels_is_kept_and_one_pixel_more_is_refused_unread(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    most = personal.MOST_PNG_PIXELS
    assert most == 25_000_000
    kept = personal.kept_avatar(grey("PNG", (5000, most // 5000)))
    assert kept is not None
    assert opened(kept.image).size == (512, 512)

    def unread(*_: object, **__: object) -> None:
        msg = "the pixels of the image are decoded"
        raise AssertionError(msg)

    beyond = grey("PNG", (most + 1, 1))
    monkeypatch.setattr(Image.Image, "load", unread)
    monkeypatch.setattr(Image.Image, "thumbnail", unread)
    assert personal.kept_avatar(beyond) is None


@pytest.mark.story("US-3620")
def test_a_jpeg_beyond_the_most_pixels_of_a_png_is_kept_and_reduced() -> None:
    size = (6000, 4500)
    assert size[0] * size[1] > personal.MOST_PNG_PIXELS
    kept = personal.kept_avatar(grey("JPEG", size))
    assert kept is not None
    assert (kept.media_type, opened(kept.image).size) == ("image/jpeg", (512, 384))


class Watched:
    """A bounded semaphore that tells when a decoding tries to enter it, and when it enters."""

    def __init__(self, size: int) -> None:
        self.inner = threading.BoundedSemaphore(size)
        self.tried = threading.Semaphore(0)
        self.entered = threading.Semaphore(0)

    def __enter__(self) -> None:
        self.tried.release()
        assert self.inner.acquire(timeout=30)
        self.entered.release()

    def __exit__(self, *_: object) -> None:
        self.inner.release()


@pytest.mark.story("US-3620")
def test_a_fifth_decoding_waits_for_one_of_the_first_four(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    most = personal.MOST_DECODINGS
    assert most == 4
    watched = Watched(most)
    monkeypatch.setattr(personal, "_decodings", watched)
    go = threading.Semaphore(0)
    turn = personal.ImageOps.exif_transpose

    def held(image: Image.Image) -> Image.Image | None:
        assert go.acquire(timeout=30)
        return turn(image)

    monkeypatch.setattr(personal.ImageOps, "exif_transpose", held)
    results: list[Avatar | None] = []
    failures: list[BaseException | None] = []
    # An exception of a thread is gathered here and raised by the test, after the joins.

    def gather(args: threading.ExceptHookArgs) -> None:
        failures.append(args.exc_value)

    monkeypatch.setattr(threading, "excepthook", gather)

    def decode() -> None:
        results.append(personal.kept_avatar(PNG))

    threads = [threading.Thread(target=decode, daemon=True) for _ in range(most + 1)]
    for thread in threads:
        thread.start()
    try:
        # Five try to enter, four enter and hold their turn: the fifth is at the semaphore.
        for _ in range(most + 1):
            assert watched.tried.acquire(timeout=30)
        for _ in range(most):
            assert watched.entered.acquire(timeout=30)
        assert not watched.entered.acquire(timeout=0.5)
        # One of the four leaves: the fifth enters.
        go.release()
        assert watched.entered.acquire(timeout=30)
    finally:
        for _ in threads:
            go.release()
        # One deadline for all the joins, not one per thread.
        deadline = time.monotonic() + 30
        for thread in threads:
            thread.join(timeout=max(0.0, deadline - time.monotonic()))
    assert not failures, failures
    assert len(results) == most + 1
    assert all(result is not None for result in results)
