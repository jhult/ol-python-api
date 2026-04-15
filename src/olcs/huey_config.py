from huey import SqliteHuey

huey = SqliteHuey("olcs", filename="olcs_huey.db")
