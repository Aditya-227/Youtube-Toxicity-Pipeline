CREATE TABLE channels (
    channel_id TEXT PRIMARY KEY,
    channel_name TEXT
);

CREATE TABLE videos (
    video_id TEXT PRIMARY KEY,
    channel_id TEXT REFERENCES channels(channel_id),
    title TEXT,
    published_at TIMESTAMP
);

CREATE TABLE comments (
    comment_id TEXT PRIMARY KEY,
    video_id TEXT REFERENCES videos(video_id),
    author TEXT,
    text TEXT,
    published_at TIMESTAMP
);

CREATE TABLE toxicity_scores (
    id SERIAL PRIMARY KEY,
    comment_id TEXT REFERENCES comments(comment_id),
    toxicity_score FLOAT,
    sentiment_score FLOAT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE comment_topics (
    id SERIAL PRIMARY KEY,
    comment_id TEXT REFERENCES comments(comment_id),
    topic TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE TABLE toxicity_forecasts (
    id SERIAL PRIMARY KEY,
    channel_id TEXT REFERENCES channels(channel_id),
    forecast_date DATE,
    predicted_toxicity FLOAT
);
