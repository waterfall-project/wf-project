# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The build of the e2e image failing on a syncing mirror of Ubuntu, seen in the queue (#6062)."""

from wftools import queue

STAMP = "2026-12-16T09:00:0"
FETCH = (
    "E: Failed to fetch http://security.ubuntu.com/ubuntu/dists/noble-security/main/"
    "binary-amd64/Packages.gz  File has unexpected size (1612429 != 1612411). "
    "Mirror sync in progress? [IP: 91.189.92.23 80]"
)


def test_a_syncing_security_mirror_of_ubuntu_in_the_build_of_the_e2e_image_is_infrastructure() -> (
    None
):
    # US-4840: the layer of Chrome and Edge runs apt (`--with-deps`) in the build of the image of
    # the e2e; the message is that of #6062, behind the prefix BuildKit gives each line.
    text = "\n".join(
        [
            f"{STAMP}0.0000000Z #12 5.0 Get:1 http://security.ubuntu.com/ubuntu noble-security",
            f"{STAMP}1.0000000Z #12 6.1 {FETCH}",
            f"{STAMP}2.0000000Z ##[error]Process completed with exit code 1.",
        ]
    )
    catalogue = queue.read_catalogue()
    for name in ("e2e-image", "e2e-image-publish"):
        failed = queue.Job(9, name, "failure", None, None, "Run make e2e-image")
        found = queue.failures_of(42, failed, text)
        assert found
        for failure in found:
            kind, entry = catalogue.classify(failure)
            assert (kind, entry.family if entry else None) == (
                queue.INFRASTRUCTURE,
                "apt, security.ubuntu.com en synchronisation",
            )
    other = queue.failures_of(42, queue.Job(9, "back / tests", "failure", None, None, "x"), text)
    assert all(catalogue.classify(f)[0] == queue.TO_CLASSIFY for f in other)
