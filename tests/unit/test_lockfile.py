"""The repository lock as the operating system's, not a file's existence
(openspec:architecture#concurrency-and-locking; OpenSpec change `add-web-ui-write-surfaces`, 2.1).

What matters is what happens to a lock when its holder does not get to clean up, and that two
holders can never overlap, including across the moment one of them removes the file.
"""

import errno
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from strata.core import lockfile
from strata.core.repo import LockTimeoutError, Repo, repo_lock
from tests.unit._locks import held_elsewhere

_HOLDER = """
import os, sys, time
from pathlib import Path
from strata.core.repo import Repo, repo_lock

repo = Repo(root=Path(sys.argv[1]), config={})
with repo_lock(repo):
    # Say who the holder is: on Windows the process `Popen` starts can be a launcher that runs
    # the interpreter as a child, so `Popen.pid` is not the process that holds the lock. The file
    # is written whole and then moved into place, so a reader never sees half of it.
    ready = Path(sys.argv[2])
    ready.with_suffix(".tmp").write_text(str(os.getpid()), encoding="utf-8")
    os.replace(ready.with_suffix(".tmp"), ready)
    time.sleep(120)
"""


def _repo(tmp_path: Path) -> Repo:
    return Repo(root=tmp_path, config={})


def _try_to_take(repo: Repo, timeout: float, *, match: str) -> None:
    """Expect the lock to stay held by someone else for the whole `timeout`."""
    with pytest.raises(LockTimeoutError, match=match), repo_lock(repo, timeout=timeout):
        pass


def _wait_for(path: Path, process: subprocess.Popen[bytes], seconds: float = 60) -> None:
    deadline = time.monotonic() + seconds
    while not path.exists():
        if process.poll() is not None:
            raise AssertionError(f"the holder exited early with {process.returncode}")
        if time.monotonic() > deadline:
            raise AssertionError("the holder never took the lock")
        time.sleep(0.05)


def test_a_holder_killed_without_cleaning_up_does_not_strand_the_lock(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    ready = tmp_path / "ready"
    holder = subprocess.Popen([sys.executable, "-c", _HOLDER, str(tmp_path), str(ready)])
    try:
        _wait_for(ready, holder)
        holder_pid = int(ready.read_text(encoding="utf-8"))

        # While it is alive, the lock is its, and a waiter is told who has it.
        _try_to_take(repo, 0.3, match=str(holder_pid))

        holder.kill()  # SIGKILL on POSIX, TerminateProcess on Windows: no chance to clean up
        holder.wait(timeout=30)

        with repo_lock(repo, timeout=10) as held:
            assert held.reclaimed_from == holder_pid
    finally:
        if holder.poll() is None:
            holder.kill()
            holder.wait(timeout=30)

    assert not (tmp_path / ".strata" / "lock").exists()


def test_a_waiter_gets_the_lock_when_the_holder_lets_go(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    holding = threading.Event()
    order: list[str] = []

    def hold() -> None:
        with repo_lock(repo):
            holding.set()
            time.sleep(0.4)
            order.append("holder done")

    thread = threading.Thread(target=hold)
    thread.start()
    assert holding.wait(10)
    with repo_lock(repo, timeout=10):
        order.append("waiter in")
    thread.join()

    assert order == ["holder done", "waiter in"]


def test_two_holders_never_overlap_even_as_the_file_is_removed_and_recreated(
    tmp_path: Path,
) -> None:
    """Every release removes the file while others may be waiting on it; none of that may let two
    holders in at once, or the read-modify-write below would lose updates."""
    repo = _repo(tmp_path)
    counter = tmp_path / "counter"
    counter.write_text("0", encoding="utf-8")
    failures: list[BaseException] = []

    def work() -> None:
        try:
            for _ in range(25):
                with repo_lock(repo, timeout=60):
                    value = int(counter.read_text(encoding="utf-8"))
                    time.sleep(0.0005)
                    counter.write_text(str(value + 1), encoding="utf-8")
        except BaseException as exc:  # pragma: no cover - reported below
            failures.append(exc)

    threads = [threading.Thread(target=work) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert failures == []
    assert counter.read_text(encoding="utf-8") == "200"
    assert not (tmp_path / ".strata" / "lock").exists()


def test_the_lock_file_holds_the_holders_process_id_only_while_held(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    lock_path = tmp_path / ".strata" / "lock"

    with repo_lock(repo):
        assert lock_path.read_text(encoding="ascii").strip().isdigit()

    assert not lock_path.exists()


def test_a_timeout_when_the_holder_cannot_be_named_says_unknown(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    lock_path = tmp_path / ".strata" / "lock"

    with held_elsewhere(repo):  # repo_lock is re-entrant within one thread
        lock_path.write_text("not a number", encoding="ascii")
        _try_to_take(repo, 0.2, match="held by process unknown")


def _refuse_opens(monkeypatch: pytest.MonkeyPatch, *, times: int | None) -> list[object]:
    """Make `os.open` answer `PermissionError`, as Windows does to an open that lands while another
    handle is removing the file: `times` times and then truly open, or for good if `times` is None.
    Returns the paths it refused."""
    real_open = os.open
    refused: list[object] = []

    def refusing(path: object, flags: int, mode: int = 0o777) -> int:
        if times is None or len(refused) < times:
            refused.append(path)
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return real_open(path, flags, mode)  # type: ignore[call-overload,no-any-return]

    monkeypatch.setattr(os, "open", refusing)
    return refused


def test_a_waiter_refused_by_a_release_in_progress_tries_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The lock file is removed on every release, and on Windows an open that lands while that
    removal is under way is refused (a sharing violation, reported as EACCES). Two writers on one
    file hit it now and then, and the one refused died on `PermissionError` instead of waiting
    for the lock it was about to be given."""
    monkeypatch.setattr(lockfile, "_OPEN_REFUSALS_TO_RETRY", (PermissionError,))
    refused = _refuse_opens(monkeypatch, times=3)
    lock_path = tmp_path / "lock"

    fd, previous = lockfile.acquire(lock_path, timeout=10)
    lockfile.release(lock_path, fd)

    assert len(refused) == 3
    assert previous is None


def test_an_open_that_stays_refused_is_raised_when_the_wait_is_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Trying again is for a refusal that passes. One that does not (the file is not the user's to
    open) ends with the wait, as the error it is, not as a lock held by someone."""
    monkeypatch.setattr(lockfile, "_OPEN_REFUSALS_TO_RETRY", (PermissionError,))
    _refuse_opens(monkeypatch, times=None)
    started = time.monotonic()

    with pytest.raises(PermissionError):
        lockfile.acquire(tmp_path / "lock", timeout=0.3)

    assert time.monotonic() - started >= 0.3


@pytest.mark.skipif(sys.platform == "win32", reason="Windows retries a refused open, by design")
def test_where_a_refusal_is_a_real_one_it_is_raised_at_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On POSIX a `PermissionError` from the open is the file's permissions, which waiting does
    not change; a person should not sit out the whole timeout to be told so."""
    refused = _refuse_opens(monkeypatch, times=None)
    started = time.monotonic()

    with pytest.raises(PermissionError):
        lockfile.acquire(tmp_path / "lock", timeout=5)

    assert len(refused) == 1
    assert time.monotonic() - started < 1
