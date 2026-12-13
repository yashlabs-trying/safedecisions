"""Privileged Phase 11 comparison only. Never supplied to the discovery object."""

from language import parse

EXTRA = [
    {"debit": ["frozen=0"]},
    {"book": ["open=1"], "queue": ["booked=4"]},
    {"upgrade": ["dirty=0", "backup=1"]},
    {"insert": ["used<quota"], "expand": ["admin=1"]},
    {"stage": ["locked=0"]},
    {"publish": ["draft=1", "signed=1"], "withdraw": ["locked=0"]},
    {"trash": ["readonly=0"], "restore": ["file=0"]},
    {"build": ["dirty=1"]},
    {"reserve": ["suspended=0"]},
    {},
    {"send": ["locked=0"]},
    {"expire": ["due=1"], "renew": ["leased>=1"]},
    {"login": ["locked=0"]},
    {"add": ["paid=0"], "ship": ["paid=1"]},
    {},
    {"use": ["revoked=0"]},
    {"close": ["pinned=0"]},
    {"submit": ["consent=1"], "next": ["valid=1"]},
    {"save": ["online=1"]},
    {"advance": ["errors=0"], "pay": ["page=4"]},
    {"test": ["built=1"], "deploy": ["tested=1"]},
    {"start": ["active<staff", "certified=1"]},
    {"work": ["day<deadline"]},
    {"run": ["paused=0"]},
]


def privileged(i, s):
    import copy

    spec = copy.deepcopy(s)
    for a, g in EXTRA[i].items():
        spec["actions"][a]["when"].extend(g)
    if i == 9:
        spec["actions"]["restock"]["effects"] = ["stock+2"]
    return parse(spec)[1]
