from trusttrace.domain import Perm


def test_expired_credential_is_still_used(company):
    world, truth, _ = company
    cred = next(c for c in world.credentials if c.subject == "int:supplynet-feed")
    assert truth.drift_onset["int:supplynet-feed"] == cred.expires_at
    assert any(e.credential == cred.id and e.ts > cred.expires_at for e in world.events)


def test_only_one_owner_change_went_ungoverned(company):
    world, truth, _ = company
    changed = {e.target for e in world.events if e.type == "owner.changed"}
    assert changed == {"machine:gateway-1", "machine:gateway-2"}
    assert changed & truth.drift_onset.keys() == {"machine:gateway-2"}


def test_retired_application_kept_its_account_running(company):
    world, _, _ = company
    app = world.nodes["app:legacy-billing"]
    assert any(e.actor == app.runs_as and e.ts > app.retired_at for e in world.events)


def test_every_inflated_identity_has_a_start_date(company):
    _, truth, _ = company
    assert truth.inflated <= truth.drift_onset.keys()


def test_accumulation_happens_in_several_small_steps(company):
    world, _, _ = company
    times = {g.granted_at for g in world.grants if g.principal == "wl:batch-runner-03"}
    assert len(times) >= 7
    assert Perm("app:web-store", "write") in {g.perm for g in world.grants if g.principal == "wl:batch-runner-03"}


def test_nobody_uses_a_permission_before_it_is_granted(company):
    world, _, _ = company
    granted = {(g.principal, g.perm): g.granted_at for g in world.grants}
    for e in world.events:
        start = granted.get((e.actor, Perm(e.target, e.action)))
        assert start is None or e.type != "access" or e.ts >= start
