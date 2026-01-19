from database.models import engine, Base


def create_tables():
    Base.metadata.create_all(bind=engine)
    print("Tables created +")