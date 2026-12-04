"""What a project's remote and a lead cannot do to an instance: openspec:hosted-deployment
#hosted-security-baseline and #isolation-between-projects (the security review of task 4.6)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from strata import gitio
from strata.core import records as records_mod
from strata.hosted import members as members_mod
from strata.hosted.instance import InstanceError, check_remote_url
from tests.integration._hosted import (
    hosted,
    local_clone,
    make_instance,
    post,
    push_to_bare,
    seed_review,
)


def test_a_symbolic_link_pushed_to_the_remote_is_checked_out_as_a_plain_file(
    tmp_path: Path,
) -> None:
    seed = seed_review(tmp_path, records=2)
    link = seed.root / "protocol" / "question.md"
    link.unlink(missing_ok=True)
    os.symlink("../../instance/secrets.key", link)
    gitio.add_all(seed.root)
    gitio.commit(
        seed.root, "test: a link out of the project\n\nStrata-Op: test\nStrata-Actor: ethan\n"
    )
    bare = push_to_bare(seed, tmp_path / "remote.git")
    instance = make_instance(tmp_path)

    instance.add_project("spacing", remote=str(bare))

    checked_out = instance.project_dir("spacing") / "protocol" / "question.md"
    assert not checked_out.is_symlink()
    assert checked_out.read_text(encoding="utf-8") == "../../instance/secrets.key"
    assert gitio.get_config(instance.project_dir("spacing"), "core.symlinks") == "false"


def test_an_instance_refuses_a_project_that_already_has_a_symbolic_link(tmp_path: Path) -> None:
    world = hosted(tmp_path)
    root = world.instance.project_dir("spacing")
    os.symlink("/etc/hostname", root / "protocol" / "leak.md")

    with pytest.raises(InstanceError, match="symbolic link"):
        world.instance.secure_project("spacing")


def test_the_only_lead_cannot_be_demoted_by_the_members_form(tmp_path: Path) -> None:
    world = hosted(tmp_path)
    (lead,) = members_mod.leads_of(world.instance, "spacing")

    with pytest.raises(members_mod.MembershipError, match="only lead"):
        members_mod.add_member(
            world.instance, "spacing", lead.username, actor=lead.actor, role="observer", by="test"
        )
    assert members_mod.membership(world.instance, "spacing", lead.username).role == "lead"  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "url",
    ["ssh://deploy:hunter2@git.example.org/review.git", "https://token@git.example.org/r.git"],
)
def test_a_remote_url_with_a_credential_in_it_is_refused(url: str) -> None:
    with pytest.raises(InstanceError, match="user name or token"):
        check_remote_url(url)


def test_a_batch_pushed_to_the_remote_cannot_read_or_import_a_file_outside_the_project(
    tmp_path: Path,
) -> None:
    # docs/security-review-hosted-3.md, F1. `.strata/tmp/` is ignored, but `git add -f` overrides
    # that in the pusher's own clone, so a batch.json of their choosing arrives with the next pull.
    world = hosted(tmp_path)
    olive = world.signed_in("olive")  # an observer, who may only read
    assert olive.get("/p/spacing/").status_code == 200  # the project's state is now cached
    elsewhere = tmp_path / "another-project" / "pool.csv"
    elsewhere.parent.mkdir()
    elsewhere.write_text("ConfidentialColumn,AnotherSecret\n1,2\n3,4\n", encoding="utf-8")
    batch_id = "A" * 22  # a value the pusher chooses
    staged = world.instance.project_dir("spacing") / ".strata" / "tmp" / "uploads" / batch_id
    climbing = os.path.relpath(elsewhere, staged).replace(os.sep, "/")
    mallory = local_clone(world.bare, tmp_path / "mallory-laptop")
    forged = mallory.root / ".strata" / "tmp" / "uploads" / batch_id
    forged.mkdir(parents=True)
    (forged / "batch.json").write_text(
        json.dumps(
            {
                "created": world.clock(),
                "context": {},
                "files": [{"name": climbing, "label": "pool.csv", "size": 36}],
            }
        ),
        encoding="utf-8",
    )
    gitio.run(["add", "-f", "--", f".strata/tmp/uploads/{batch_id}"], cwd=mallory.root)
    gitio.commit(mallory.root, "a batch of my own\n\nStrata-Op: test\nStrata-Actor: sam\n")
    gitio.run(["push", "origin", "HEAD:main"], cwd=mallory.root)

    world.server.sync.sync_now("spacing", "ethan")  # the instance pulls it

    assert (staged / "batch.json").exists()  # it did arrive
    page = olive.get(f"/p/spacing/import/review/{batch_id}")
    assert page.status_code == 404
    assert "ConfidentialColumn" not in page.text and "AnotherSecret" not in page.text
    before = len(records_mod.read_records(world.repo))
    lead = world.signed_in("ethan.g")
    confirmed = post(lead, f"/import/review/{batch_id}", {"rationale": "Importing the export."})
    assert confirmed.status_code == 404
    assert len(records_mod.read_records(world.repo)) == before
    # Pulling it did not stop the project syncing, and discarding it does not dirty the tree.
    world.server.sync.sync_now("spacing", "ethan")
    assert world.server.sync.status("spacing").last_error is None
    assert not gitio.is_dirty(world.instance.project_dir("spacing"))
