# SPDX-FileCopyrightText: 2026 waterfall-project
# SPDX-License-Identifier: AGPL-3.0-only
"""The guard of the images a test of the tools starts: each is the mirror's, by digest (#6310).

``tools / check`` failed when Docker Hub answered 502 to a pull of a test. The conftest wraps
``subprocess.run`` for every test: a ``docker run|create|pull`` whose image is not pinned by its
digest, held by the manifest of the mirror and, where the chain poses ``WATERFALL_MIRROR``, prefixed
by it, is refused before it starts; so is a ``docker build`` of a Dockerfile that reads the mirror
(``ARG WATERFALL_MIRROR``) without the build argument. An image a test built itself, by
``--tag``, is its own. Nothing is listed by hand: a command added to a test is read at its call.

What is not guarded: only ``subprocess.run`` is wrapped, so ``subprocess.Popen``, ``call`` and
``check_call`` start unwatched; ``docker compose`` (``up`` pulls) is not read, the references of the
Compose files being checked by ``mirror.drift()`` and not at run time; a command wrapped in
``sh -c``, ``env`` or ``sudo`` is not seen, the program being no longer ``docker``; and a test that
replaces ``subprocess.run`` by its own mock starts nothing, and is not watched.
"""

import os
from pathlib import Path

from wftools import mirror

# The options of ``docker run|create`` that take a value in the next word.
VALUED = frozenset(
    [
        "--add-host",
        "--cap-add",
        "--cap-drop",
        "--cidfile",
        "--cpus",
        "--device",
        "--dns",
        "--dns-search",
        "--entrypoint",
        "--env",
        "--env-file",
        "--expose",
        "--group-add",
        "--health-cmd",
        "--health-interval",
        "--health-retries",
        "--health-timeout",
        "--hostname",
        "--ip",
        "--ipc",
        "--label",
        "--log-driver",
        "--memory",
        "--mount",
        "--name",
        "--net",
        "--network",
        "--pid",
        "--pids-limit",
        "--platform",
        "--publish",
        "--pull",
        "--restart",
        "--security-opt",
        "--shm-size",
        "--stop-timeout",
        "--sysctl",
        "--tmpfs",
        "--ulimit",
        "--user",
        "--volume",
        "--volumes-from",
        "--workdir",
        "-e",
        "-h",
        "-l",
        "-m",
        "-p",
        "-u",
        "-v",
        "-w",
    ]
)
BUILD_VALUED = frozenset(
    {"--build-arg", "--tag", "-t", "--file", "-f", "--output", "--target", "--secret"}
)
PULLING = ("run", "create", "pull")
# ``docker image pull`` and ``docker container run|create`` are the same commands, said longer.
LONG_FORMS = {"image": ("pull",), "container": ("run", "create")}


def _skip(command: list[str]) -> int:
    """Give the number of words before the options: ``docker run`` 2, ``docker image pull`` 3."""
    return 3 if len(command) > 2 and command[2] in LONG_FORMS.get(command[1], ()) else 2


def _pulling(command: list[str]) -> bool:
    """Say whether a command is a ``docker run|create|pull``, in its short or long form."""
    return _docker(command, PULLING) or (
        _docker(command, tuple(LONG_FORMS)) and _skip(command) == 3
    )


def image_of(command: list[str]) -> str | None:
    """Give the image a ``docker run|create|pull`` names: the first word no option takes."""
    words = iter(command[_skip(command) :])
    for word in words:
        if word in VALUED:
            next(words, None)
        elif not word.startswith("-"):
            return word
    return None


def build_of(
    command: list[str], cwd: str | os.PathLike[str] | None = None
) -> tuple[Path, list[str]]:
    """Give the Dockerfile of a ``docker build`` and the tags it gives.

    The paths of the command are read from the ``cwd=`` of the call, as Docker does.
    """
    tags: list[str] = []
    dockerfile: Path | None = None
    positional: list[str] = []
    words = command[2:]
    index = 0
    while index < len(words):
        word = words[index]
        if word in BUILD_VALUED:
            value = words[index + 1] if index + 1 < len(words) else ""
            if word in ("--tag", "-t"):
                tags.append(value)
            elif word in ("--file", "-f"):
                dockerfile = Path(value)
            index += 2
            continue
        if word.startswith("--tag="):
            tags.append(word.split("=", 1)[1])
        elif not word.startswith("-"):
            positional.append(word)
        index += 1
    context = Path(positional[-1]) if positional else Path()
    found = dockerfile or context / "Dockerfile"
    return (Path(cwd) / found if cwd is not None else found), tags


def _docker(command: list[str], verbs: tuple[str, ...]) -> bool:
    return len(command) > 1 and Path(command[0]).name == "docker" and command[1] in verbs


def tagged(command: list[str]) -> set[str]:
    """Give the names a ``docker build`` gives its image."""
    return set(build_of(command)[1]) if _docker(command, ("build",)) else set()


def _unmirrored(image: str) -> str | None:
    """Say why an image is not the mirror's: prefix, digest, manifest."""
    prefix = os.environ.get("WATERFALL_MIRROR", "")
    if not image.startswith(prefix):
        return f"{image} is not prefixed by WATERFALL_MIRROR={prefix}"
    found = mirror.PINNED.fullmatch(image.removeprefix(prefix))
    if found is None:
        return f"{image} is not an image pinned by its digest"
    held, _ = mirror.manifest()
    if found["path"] not in held:
        return f"{image} is not in {mirror.MANIFEST}"
    if held[found["path"]].named != f"{found['path']}:{found['tag']}@{found['digest']}":
        return f"{image} is not the tag and digest {mirror.MANIFEST} holds"
    return None


def _unarged(command: list[str], cwd: str | os.PathLike[str] | None) -> str | None:
    """Say why a ``docker build`` does not give the mirror to a Dockerfile that reads it."""
    dockerfile = build_of(command, cwd)[0]
    wanted = f"WATERFALL_MIRROR={os.environ.get('WATERFALL_MIRROR', '')}"
    passed = any(word.removeprefix("--build-arg=") == wanted for word in command[2:])
    if "ARG WATERFALL_MIRROR" in _text(dockerfile) and not passed:
        return f"{dockerfile} reads the mirror: pass --build-arg {wanted}"
    return None


def refused(
    command: list[str], built: set[str], cwd: str | os.PathLike[str] | None = None
) -> str | None:
    """Say why a command is refused, or ``None``: the images it pulls are the mirror's."""
    if _pulling(command):
        image = image_of(command)
        if image is None:
            return f"{' '.join(command[: _skip(command)])}: no image found in the command"
        return None if image in built else _unmirrored(image)
    return _unarged(command, cwd) if _docker(command, ("build",)) else None


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8") if path.is_file() else ""
