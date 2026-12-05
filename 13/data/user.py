from .db_sessions import SQLAlchemyBase
import sqlalchemy as sq
from sqlalchemy import orm

class User(SQLAlchemyBase):
    __tablename__ = 'users'
    id = sq.Column(sq.Integer, primary_key=True, autoincrement=True)
    vk_id = sq.Column(sq.Integer, unique=True, nullable=False)
    state = sq.Column(sq.String, nullable=True)
    tasks = orm.relationship('Task', back_populates='user')