# forecast.py
import os
import psycopg2
import pandas as pd
from prophet import Prophet
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
PGHOST = os.getenv("PGHOST")
PGPORT = os.getenv("PGPORT", 5432)
PGUSER = os.getenv("PGUSER")
PGPASSWORD = os.getenv("PGPASSWORD")
PGDATABASE = os.getenv("PGDATABASE")

def get_daily_toxicity_series(days_back=365, channel_id=None, topic_id=None):
    """
    Aggregates the average daily toxicity.
    Can be filtered by channel or topic.
    """
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    # This query joins all our tables to get daily avg toxicity
    query = """
      SELECT 
        date_trunc('day', c.published_at) as day, 
        avg(t.toxicity) as avg_toxicity
      FROM comments_clean c
      JOIN toxicity_scores t ON c.comment_id = t.comment_id
      JOIN comment_topics ct ON c.comment_id = ct.comment_id
      WHERE c.published_at >= now() - interval '%s days'
    """
    
    params = [days_back]
    
    # Add optional filters
    if channel_id:
        query += " AND c.channel_id = %s"
        params.append(channel_id)
    if topic_id is not None:
        query += " AND ct.topic_id = %s"
        params.append(topic_id)
        
    query += " GROUP BY day HAVING count(c.comment_id) > 5 ORDER BY day" # Only forecast days with a few comments

    cur.execute(query, tuple(params))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    
    if not rows:
        return pd.DataFrame(columns=['ds','y'])
        
    # Format for Prophet (Prophet requires columns 'ds' for date and 'y' for value)
    df = pd.DataFrame(rows, columns=['ds','y'])
    df['ds'] = pd.to_datetime(df['ds'])
    return df

def write_forecast_to_db(forecast_df, channel_id, topic_id, horizon_days=14):
    """
    Writes the forecast data into our forecasts table
    """
    conn = psycopg2.connect(host=PGHOST, port=PGPORT, user=PGUSER, password=PGPASSWORD, dbname=PGDATABASE)
    cur = conn.cursor()
    
    # Only save the future forecast dates
    future_forecasts = forecast_df[forecast_df['ds'] > pd.Timestamp.now()]

    for _, row in future_forecasts.iterrows():
        # Insert the forecast, linking it to the channel/topic we modeled
        cur.execute("""
         INSERT INTO toxicity_forecasts 
            (channel_id, topic_id, forecast_date, forecast_value, model_name, horizon_days)
         VALUES (%s,%s,%s,%s,%s,%s)
         ON CONFLICT (id) DO NOTHING;
        """, (
            channel_id, 
            topic_id, 
            row['ds'].date(), 
            float(row['yhat']),  # yhat is the Prophet name for the forecasted value
            'prophet', 
            horizon_days
        ))
        
    conn.commit()
    cur.close()
    conn.close()

if __name__ == "__main__":
    # This example forecasts the overall trend (channel=None, topic=None)
    print("Fetching time series data...")
    main_series_df = get_daily_toxicity_series(days_back=730) # Use 2 years of data
    
    if main_series_df.empty or len(main_series_df) < 10:
        print("Not enough historical data to create a forecast.")
        exit(0)

    print("Training Prophet model...")
    model = Prophet()
    model.fit(main_series_df) # Prophet 'fits' the data

    # Create a dataframe for the next 14 days to predict
    future = model.make_future_dataframe(periods=14)
    forecast = model.predict(future)
    print("Forecast complete.")

    # Save the new 14-day forecast into our database
    # We pass None for channel/topic to signify this is the "overall" forecast
    write_forecast_to_db(forecast, channel_id=None, topic_id=None, horizon_days=14)
    
    print(f"Successfully saved 14-day forecast to toxicity_forecasts table.")
    
    # You could adapt this to loop through all topics or channels
    # to create individual forecasts for each one.