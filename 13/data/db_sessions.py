from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
import os
SQLAlchemyBase = declarative_base()
os.makedirs('db', exist_ok=True)
engine = create_engine('sqlite:///tasks.db?check_same_thread=False')
create_session = sessionmaker(bind=engine)

from . import __all_models
SQLAlchemyBase.metadata.create_all(engine)