"""Backward-compatible shim — use labelapp.repositories.stones_repository."""

from labelapp.repositories.stones_repository import (
    StonesRepository,
    get_stones_repository,
)

_repo = get_stones_repository()


def load_stones():
    return _repo.list_all()


def save_stones(names):
    return _repo.save(names)


def add_stone(name):
    return _repo.add(name)


def remove_stone(name):
    return _repo.remove(name)


def invalidate_stone_cache():
    _repo.invalidate_cache()
