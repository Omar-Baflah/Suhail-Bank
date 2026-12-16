"""Keep a policy topic only after a response with a matching source header."""

import re


def main(answer: str, context: str, candidate: str, previous: str) -> dict:
    headers = set(re.findall(r"^\[([^\]\n]+)\]", context, re.MULTILINE))
    _, line, refs = answer.rpartition("\n")
    supported = line and refs and set(refs.split(" · ")) <= headers
    return {"state": candidate if supported else previous}
