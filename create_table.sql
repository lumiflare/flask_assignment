PRAGMA foreign_keys = true;
DROP TABLE IF EXISTS companies;
CREATE TABLE companies (
    id INTEGER PRIMARY KEY,
    name VARCHAR
);
DROP TABLE IF EXISTS artists;
CREATE TABLE artists (
    id INTEGER PRIMARY KEY,
    name VARCHAR,
    member_id INTEGER,
    FOREIGN KEY (member_id) REFERENCES artists (id)
);
DROP TABLE IF EXISTS originals;
CREATE TABLE originals (
    id INTEGER PRIMARY KEY,
    type VARCHAR,
    author VARCHAR,
    start_year TEXT
);
DROP TABLE IF EXISTS anime;
CREATE TABLE anime (
    id INTEGER PRIMARY KEY,
    title VARCHAR,
    synopsis VARCHAR,
    rating REAL,
    theme_song VARCHAR,
    original_id INTEGER,
    company_id INTEGER,
    artist_id INTEGER,
    FOREIGN KEY (original_id) REFERENCES originals (id),
    FOREIGN KEY (company_id) REFERENCES companies (id),
    FOREIGN KEY (artist_id) REFERENCES artists (id)
);
DROP TABLE IF EXISTS genres;
CREATE TABLE genres (
    id INTEGER PRIMARY KEY,
    anime_id INTEGER,
    name VARCHAR,
    FOREIGN KEY (anime_id) REFERENCES anime (id)
);
DROP TABLE IF EXISTS broadcast_media;
CREATE TABLE broadcast_media (
    id INTEGER PRIMARY KEY,
    name VARCHAR,
    fee INTEGER
);

DROP TABLE IF EXISTS anime_broadcast_media;
CREATE TABLE anime_broadcast_media (
    anime_id INTEGER,
    broadcast_media_id INTEGER,
    PRIMARY KEY (anime_id, broadcast_media_id),
    FOREIGN KEY (anime_id) REFERENCES anime (id),
    FOREIGN KEY (broadcast_media_id) REFERENCES broadcast_media (id)
);
CREATE VIEW media AS
SELECT d.anime_id , b.name , b.fee
FROM anime_broadcast_media d
JOIN broadcast_media b
ON d.broadcast_media_id = b.id;