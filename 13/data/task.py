from .db_sessions import SQLAlchemyBase
import sqlalchemy as sq
from sqlalchemy import orm

class Task(SQLAlchemyBase):
    __tablename__ = 'tasks'
    id = sq.Column(sq.Integer, primary_key=True, autoincrement=True)
    user_id = sq.Column(sq.Integer, sq.ForeignKey('users.id'), nullable=False)
    text = sq.Column(sq.String, nullable=False)
    is_done = sq.Column(sq.Boolean, default=False, nullable=False)
    user = orm.relationship('User', back_populates='tasks')