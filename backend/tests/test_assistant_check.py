import pytest

from trusttrace.assistant.check import MAX_STATEMENTS, Checker, Statement
from trusttrace.assistant.facts import Dossier, Fact

FACTS = Dossier("agent:sweeper", (
    Fact("S1", "observed", "agent:sweeper holds app:pay#admin without approval and never used it."),
    Fact("S2", "observed", "agent:sweeper used app:store#write 75 times since 17 September 2026."),
    Fact("S3", "calculated", "The trust drift of agent:sweeper is 68.2 out of 100, above the alert line of 30."),
    Fact("S4", "simulated", "If agent:sweeper were compromised, the attacker could reach data:card-numbers over 4 routes."),
    Fact("S5", "inferred", "wl:night-runner may be linked to agent:sweeper, a guess with 92% confidence."),
    Fact("S6", "declared", "app:pay#read was approved for agent:sweeper, which is in the registry."),
    Fact("S7", "inferred", "wl:night-runner-03 may be linked to agent:sweeper."),
))
CHECK = Checker(FACTS, ["wl:night-runner", "data:card-numbers", "human:mara-berg", "app:storefront"])


def problem(text, *sources, kind="fact"):
    return CHECK.problem(Statement(text, kind, sources))


@pytest.mark.parametrize(("text", "sources"), [
    ("The agent never used its admin permission, which nobody approved.", ["S1"]),
    ("It was used 75 times since 2026-09-17.", ["S2"]),
    ("Its drift is about 68, more than twice the alert line.", ["S3"]),
    ("An attacker could reach data:card-numbers over four routes.", ["S4"]),
    ("Night runner may be linked to it, with 92 percent confidence.", ["S5"]),
    ("agent:sweeper has admin on app:pay, and it wrote to app:store 75 times.", ["S1", "S2"]),
    ("Reading app:pay was approved.", ["S6"]),
    ("wl:night-runner-03 may be linked to it.", ["S7"])])
def test_faithful_sentences_pass(text, sources):
    assert problem(text, *sources) is None


@pytest.mark.parametrize(("text", "sources", "why"), [
    ("The agent holds admin.", [], "cites no fact"),
    ("The agent holds admin.", ["S99"], "does not exist"),
    ("agent:ghost holds app:pay#admin.", ["S1"], "agent:ghost"),
    ("agent:sweeper used app:pay#write.", ["S1"], "app:pay#write"),
    ("Mara Berg gave it this permission.", ["S1"], "mara berg"),
    ("It used the permission 76 times.", ["S2"], "76"),
    ("It used admin 75 times.", ["S1"], "75"),
    ("Its confidence is 75%.", ["S2"], "75%"),
    ("Four people used it.", ["S2"], "says 4"),
    ("This started on 17 October 2026.", ["S2"], "October"),
    ("This started on 2026-09-18.", ["S2"], "18"),
    ("This started on 17 May 2026.", ["S2"], "May"),
    ("This agent is safe.", ["S1"], "safe"),
    ("This is a confirmed vulnerability.", ["S1"], "confirm"),
    ("The agent has not been hacked.", ["S1"], "hack"),
    ("Admin was approved.", ["S1"], "around"),
    ("Reading app:pay was never approved.", ["S6"], "around"),
    ("The agent is unregistered.", ["S6"], "around"),
    ("The agent was compromised.", ["S4"], "something that happened"),
    ("The attacker reaches data:card-numbers.", ["S4"], "simulation as a fact"),
    ("See https://example.com for more.", ["S1"], "link"),
    ("Click <b>here</b>.", ["S1"], "link"),
    ("x" * 501, ["S1"], "too long")])
def test_invented_or_twisted_sentences_are_withheld(text, sources, why):
    assert why in problem(text, *sources)


def test_a_hypothesis_must_sound_like_one_and_still_invent_no_names():
    assert problem("The agent was forgotten after a test.", "S1", kind="hypothesis")
    assert problem("The agent may have been forgotten after a test.", "S1", kind="hypothesis") is None
    assert "agent:ghost" in problem("It may belong to agent:ghost.", "S1", kind="hypothesis")


def test_certainty_is_that_of_the_weakest_fact_and_not_chosen_by_the_writer():
    shown, _ = CHECK.split([
        Statement("An attacker could use admin on app:pay.", "fact", ("S1", "S4")),
        Statement("It wrote to app:store. (S2)", "fact", ("S2",)),
        Statement("The agent may be a leftover.", "hypothesis", ("S1",)),
        Statement("Ask who needs app:pay.", "next-step", ("S1",))], ("fact", "hypothesis", "next-step"))
    assert [s.status for s in shown] == ["simulated", "observed", "inferred", ""]
    assert shown[1].text == "It wrote to app:store."


def test_wrong_kinds_repeats_and_floods_are_stopped():
    good = Statement("The agent never used admin.", "fact", ("S1",))
    assert CHECK.split([good, good], ("fact",))[1] == [] and len(CHECK.split([good, good], ("fact",))[0]) == 1
    assert CHECK.split([good], ("hypothesis",))[0] == []
    many = [Statement(f"The agent never used admin{'!' * n}", "fact", ("S1",)) for n in range(MAX_STATEMENTS + 5)]
    shown, withheld = CHECK.split(many, ("fact",))
    assert len(shown) == MAX_STATEMENTS and len(withheld) == 5


def test_known_limit_a_sentence_can_pass_and_still_be_wrong():
    """Kept on purpose: the check finds invented things, not every misreading. See docs/learn/9-assistant.md."""
    assert problem("agent:sweeper used app:store because its owner asked for it.", "S2") is None
