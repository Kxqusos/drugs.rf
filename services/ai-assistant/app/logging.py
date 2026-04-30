import logging


def configure_logging(level: str, fmt: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(message)s" if fmt == "json" else "%(levelname)s:%(name)s:%(message)s",
        force=True,
    )
