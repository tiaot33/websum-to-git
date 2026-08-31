from .cli import main

__all__ = ["main"]


def _entry() -> None:
    raise SystemExit(main())
