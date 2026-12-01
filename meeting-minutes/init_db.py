from connection import Base, engine
import models.meeting_model

Base.metadata.create_all(engine)