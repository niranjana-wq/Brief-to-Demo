"""Declarative base every ORM model (app/models/*.py) inherits from."""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
