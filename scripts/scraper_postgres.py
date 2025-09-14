# scraper_postgres.py
import os, time, json
import requests
from googleapiclient.discovery import build
import psycopg2
from dotenv import load_dotenv

load_dotenv()
API_KEY = os.getenv("YOUTUBE_API_KEY")
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT", 5432)
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGDATABASE = os.getenv("PGDATABASE")

yt = build('youtube', 'v3', developerKey=API_KEY)

def fetch_comments_for_video(video_id, max_pages=10):
    comments = []
    request = yt.commentThreads().list(
        part="snippet",
        videoId=video_id,
        maxResults=100,
        textFormat='plainText'
    )
    pages = 0
    while request and pages < max_pages:
        resp = request.execute()
        for item in resp.get('items', []):
            snip = item['snippet']['topLevelComment']['snippet']
            comments.append({
                "comment_id": item['id'],
                "video_id": video_id,
                "channel_id": snip.get('authorChannelId', {}).get('value'),
                "channel_title": snip.get('authorDisplayName'),
                "author_display_name": snip.get('authorDisplayName'),
                "author_channel_id": snip.get('authorChannelId', {}).get('value'),
                "text_original": snip.get('textDisplay'),
                "published_at": snip.get('publishedAt'),
                "like_count": snip.get('likeCount', 0),
                "reply_count": item['snippet'].get('totalReplyCount', 0),
                "raw_json": item
            })
        request = yt.commentThreads().list_next(request, resp)
        pages += 1
        time.sleep(0.1)
    return comments

def upsert_comments_to_postgres(comments):
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    for c in comments:
        cur.execute("""
        INSERT INTO youtube_comments_raw (comment_id, video_id, channel_id, channel_title, author_display_name, author_channel_id, text_original, published_at, like_count, reply_count, raw_json)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (comment_id) DO UPDATE SET
          text_original = EXCLUDED.text_original,
          like_count = EXCLUDED.like_count,
          reply_count = EXCLUDED.reply_count;
        """, (
            c['comment_id'], c['video_id'], c['channel_id'], c['channel_title'],
            c['author_display_name'], c['author_channel_id'], c['text_original'],
            c['published_at'], c['like_count'], c['reply_count'], json.dumps(c['raw_json'])
        ))
    conn.commit()
    cur.close()
    conn.close()

if __name__ == "__main__":
    # Example: replace with the list of video IDs or read from a file
    video_list = ["kK8So6ljKR8", "s-NvCxf6y_c","XqZso5_gKj4","9bZkp7q19f0","F4CjW6R8o"]
    for vid in video_list:
        print("Fetching", vid)
        comments = fetch_comments_for_video(vid)
        if comments:
            upsert_comments_to_postgres(comments)
            print(f"Upserted {len(comments)} comments for {vid}")
        else:
            print("No comments found for", vid)