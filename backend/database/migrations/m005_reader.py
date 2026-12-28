VERSION = 5
NAME = "005_reader"


def upgrade(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS reader_events(
        student TEXT NOT NULL REFERENCES users(user_id), chapter TEXT NOT NULL, version TEXT NOT NULL,
        event TEXT NOT NULL, scene TEXT NOT NULL, done INTEGER NOT NULL,
        PRIMARY KEY(student, chapter, event))""")
    conn.execute("""CREATE TABLE IF NOT EXISTS reader_reviews(
        chapter TEXT, version TEXT, teacher TEXT NOT NULL, reviewed_at TEXT DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY(chapter,version))""")


def downgrade(conn):
    conn.execute("DROP TABLE IF EXISTS reader_reviews")
    conn.execute("DROP TABLE IF EXISTS reader_events")
