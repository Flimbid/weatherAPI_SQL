

import requests
import pyodbc
from pprint import pprint
from datetime import datetime
import json

HEADERS = {
    "Accept": "application/geo+json",
    "User-Agent": "weather-pipeline/1.0 (contact: segun@example.com)"
}

BASE_URL = "https://api.weather.gov"

# ============================================
# DATABASE CONFIGURATION
# ============================================
DB_CONFIG = {
    'server': 'SEGOLA',  
    'database': 'main',
    # 'UID': 'SEGOLA\Segun',
    # 'password': 'password',
    'driver': '{ODBC Driver 17 for SQL Server}'  # or '{SQL Server}'
}

# ============================================
# API FUNCTIONS
# ============================================
def get_point_metadata(lat, lon):
    url = f"{BASE_URL}/points/{lat},{lon}"
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


def get_stations_from_grid(grid_id, grid_x, grid_y, limit=5):
    url = f"{BASE_URL}/gridpoints/{grid_id}/{grid_x},{grid_y}/stations"
    params = {"limit": limit}

    response = requests.get(url, headers=HEADERS, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def get_latest_observation(station_id):
    url = f"{BASE_URL}/stations/{station_id}/observations/latest"
    response = requests.get(url, headers=HEADERS, timeout=30)
    response.raise_for_status()
    return response.json()


# ============================================
# DATA EXTRACTION FUNCTION
# ============================================
def extract_weather_data(observation_data):
    """
    Extract relevant weather data from the API response
    """
    props = observation_data["properties"]
    
    # Helper function to safely extract values
    def get_value(data):
        if data is None:
            return None
        return data.get('value')
    
    extracted_data = {
        'station_id': props.get('station', '').split('/')[-1],
        'timestamp': props.get('timestamp'),
        'text_description': props.get('textDescription'),
        'temperature_c': get_value(props.get('temperature')),
        'dewpoint_c': get_value(props.get('dewpoint')),
        'wind_direction': get_value(props.get('windDirection')),
        'wind_speed_kmh': get_value(props.get('windSpeed')),
        'wind_gust_kmh': get_value(props.get('windGust')),
        'barometric_pressure_pa': get_value(props.get('barometricPressure')),
        'sea_level_pressure_pa': get_value(props.get('seaLevelPressure')),
        'visibility_m': get_value(props.get('visibility')),
        'relative_humidity': get_value(props.get('relativeHumidity')),
        'wind_chill_c': get_value(props.get('windChill')),
        'heat_index_c': get_value(props.get('heatIndex')),
        'precipitation_last_hour_mm': get_value(props.get('precipitationLastHour')),
        'precipitation_last_3hours_mm': get_value(props.get('precipitationLast3Hours')),
        'precipitation_last_6hours_mm': get_value(props.get('precipitationLast6Hours')),
        'raw_message': props.get('rawMessage', '')
    }
    
    return extracted_data
# ============================================
# DATABASE FUNCTIONS
# ============================================
def create_db_connection():
    """
    Create and return a database connection
    """
    try:
        conn_string = (
            f"DRIVER={DB_CONFIG['driver']};"
            f"SERVER={DB_CONFIG['server']};"
            f"DATABASE={DB_CONFIG['database']};"
            f"Trusted_Connection=yes;"
            
        )
        conn = pyodbc.connect(conn_string)
        print("✓ Successfully connected to MS SQL Database")
        return conn
    except Exception as e:
        print(f"✗ Error connecting to database: {str(e)}")
        raise

def create_weather_table(conn):
    """
    Create the weather observations table if it doesn't exist
    """
    cursor = conn.cursor()
    
    create_table_query = """
    IF NOT EXISTS (SELECT * FROM sysobjects WHERE name='WeatherObservations' AND xtype='U')
    BEGIN
        CREATE TABLE WeatherObservations (
            ID INT IDENTITY(1,1) PRIMARY KEY,
            StationID NVARCHAR(50),
            ObservationTimestamp DATETIME2,
            TextDescription NVARCHAR(255),
            TemperatureC FLOAT,
            DewpointC FLOAT,
            WindDirection FLOAT,
            WindSpeedKmh FLOAT,
            WindGustKmh FLOAT,
            BarometricPressurePa FLOAT,
            SeaLevelPressurePa FLOAT,
            VisibilityM FLOAT,
            RelativeHumidity FLOAT,
            WindChillC FLOAT,
            HeatIndexC FLOAT,
            PrecipitationLastHourMm FLOAT,
            PrecipitationLast3HoursMm FLOAT,
            PrecipitationLast6HoursMm FLOAT,
            RawMessage NVARCHAR(MAX),
            InsertedAt DATETIME2 DEFAULT GETDATE(),
            CONSTRAINT UQ_StationTimestamp UNIQUE(StationID, ObservationTimestamp)
        )
        
        CREATE INDEX IX_StationID ON WeatherObservations(StationID)
        CREATE INDEX IX_ObservationTimestamp ON WeatherObservations(ObservationTimestamp)
    END
    """
    
    try:
        cursor.execute(create_table_query)
        conn.commit()
        print("✓ Table 'WeatherObservations' created or already exists")
    except Exception as e:
        print(f"✗ Error creating table: {str(e)}")
        raise
    finally:
        cursor.close()


def insert_weather_data(conn, weather_data):
    """
    Insert weather data into the database
    """
    cursor = conn.cursor()
    
    insert_query = """
    INSERT INTO WeatherObservations (
        StationID, ObservationTimestamp, TextDescription,
        TemperatureC, DewpointC, WindDirection, WindSpeedKmh, WindGustKmh,
        BarometricPressurePa, SeaLevelPressurePa, VisibilityM, RelativeHumidity,
        WindChillC, HeatIndexC, PrecipitationLastHourMm, 
        PrecipitationLast3HoursMm, PrecipitationLast6HoursMm, RawMessage
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    
    try:
        # Convert timestamp string to datetime
        timestamp = None
        if weather_data['timestamp']:
            timestamp = datetime.fromisoformat(weather_data['timestamp'].replace('Z', '+00:00'))
        
        cursor.execute(insert_query, (
            weather_data['station_id'],
            timestamp,
            weather_data['text_description'],
            weather_data['temperature_c'],
            weather_data['dewpoint_c'],
            weather_data['wind_direction'],
            weather_data['wind_speed_kmh'],
            weather_data['wind_gust_kmh'],
            weather_data['barometric_pressure_pa'],
            weather_data['sea_level_pressure_pa'],
            weather_data['visibility_m'],
            weather_data['relative_humidity'],
            weather_data['wind_chill_c'],
            weather_data['heat_index_c'],
            weather_data['precipitation_last_hour_mm'],
            weather_data['precipitation_last_3hours_mm'],
            weather_data['precipitation_last_6hours_mm'],
            weather_data['raw_message']
        ))
        
        conn.commit()
        print("✓ Weather data inserted successfully")
        return True
        
    except pyodbc.IntegrityError as e:
        if "UQ_StationTimestamp" in str(e):
            print("⚠ Duplicate record - observation already exists for this station and timestamp")
        else:
            print(f"✗ Integrity error: {str(e)}")
        return False
        
    except Exception as e:
        print(f"✗ Error inserting data: {str(e)}")
        conn.rollback()
        raise
        
    finally:
        cursor.close()


def verify_insertion(conn, station_id):
    """
    Verify the data was inserted correctly
    """
    cursor = conn.cursor()
    
    query = """
    SELECT TOP 5 
        StationID, ObservationTimestamp, TextDescription, 
        TemperatureC, RelativeHumidity, InsertedAt
    FROM WeatherObservations
    WHERE StationID = ?
    ORDER BY ObservationTimestamp DESC
    """
    
    try:
        cursor.execute(query, (station_id,))
       
        rows = cursor.fetchall()
        if rows:
                print(f"\n✓ Latest records for station {station_id}:")
                print("-" * 80)
                for row in rows:
                    print(f"  Time: {row[1]} | Temp: {row[2]}°C | Humidity: {row[3]}% | {row[4]}")
        else:
                print(f"⚠ No records found for station {station_id}")
                
    except Exception as e:
            print(f"✗ Error verifying data: {str(e)}")
    finally:
        cursor.close()