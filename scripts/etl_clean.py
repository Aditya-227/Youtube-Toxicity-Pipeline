# etl_clean.py
import os, re
import psycopg2
from langdetect import detect
import ftfy
from dotenv import load_dotenv

load_dotenv()
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT", 5432)
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGDATABASE = os.getenv("PGDATABASE")

def clean_text(s):
    if not s:
        return ""
    s = ftfy.fix_text(s)  # Fixes bad unicode
    s = re.sub(r'http\S+', '', s) # Removes URLs
    s = re.sub(r'@\w+', '', s) # Removes mentions
    s = re.sub(r'#\w+', '', s) # Removes hashtags
    s = re.sub(r'\s+', ' ', s).strip() # Removes extra whitespace
    return s

def run_etl(batch_size=1000):
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    # Select raw rows that are not yet in the clean table
    cur.execute("""
      SELECT comment_id, video_id, channel_id, text_original, published_at
      FROM youtube_comments_raw
      WHERE comment_id NOT IN (SELECT comment_id FROM comments_clean)
      LIMIT %s
    """, (batch_size,))
    
    rows = cur.fetchall()
    print(f"Found {len(rows)} new comments to clean.")
    
    cleaned_rows = 0
    for comment_id, video_id, channel_id, text_original, published_at in rows:
        text = clean_text(text_original)
        lang = None # Default to None
        
        if text: # Only try to detect language if text is not empty
            try:
                lang = detect(text)
            except Exception as e:
                # langdetect throws an error on some short/weird strings (like just emojis)
                print(f"Could not detect lang for comment {comment_id}: {e}")
                lang = 'en' # Default to 'en' if detection fails
        
        cur.execute("""
          INSERT INTO comments_clean (comment_id, video_id, channel_id, text_clean, lang, published_at)
          VALUES (%s,%s,%s,%s,%s,%s)
          ON CONFLICT (comment_id) DO NOTHING
        """, (comment_id, video_id, channel_id, text, lang, published_at))
        cleaned_rows += 1

    conn.commit()
    cur.close()
    conn.close()
    print(f"Successfully cleaned and inserted {cleaned_rows} comments.")

if __name__ == "__main__":
    run_etl()