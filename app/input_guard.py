"""Limit model input before generation."""


def main(question: str) -> dict:
    return {"question": question if 0 < len(question) <= 800 else ""}
