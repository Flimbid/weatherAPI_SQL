import requests
import pyodbc
from pprint import pprint
from datetime import datetime
import json
from funct import *


# ============================================
# MAIN EXECUTION
# ============================================
if __name__ == "__main__":
    print("=" * 80)
    print("WEATHER DATA PIPELINE - Weather.gov to MS SQL")
    print("=" * 80)
    
    # New York City coordinates
    latitude = 40.712776
    longitude = -74.005974
    
    try:
        # STEP 1: Resolve point
        print(f"\n[1/6] Resolving coordinates ({latitude}, {longitude})...")
        point_data = get_point_metadata(latitude, longitude)
        
        properties = point_data["properties"]
        grid_id = properties["gridId"]
        grid_x = properties["gridX"]
        grid_y = properties["gridY"]
        
        print(f"✓ Grid info: {grid_id} {grid_x},{grid_y}")
        
        # STEP 2: Get stations via grid
        print(f"\n[2/6] Fetching nearby weather stations...")
        stations_data = get_stations_from_grid(grid_id, grid_x, grid_y)
        
        print("✓ Nearby stations:")
        for feature in stations_data["features"]:
            print(f"  - {feature['properties']['stationIdentifier']}")
        
        station_id = stations_data["features"][0]["properties"]["stationIdentifier"]
        print(f"\n✓ Using station: {station_id}")
        
        # STEP 3: Latest observation
        print(f"\n[3/6] Fetching latest observation from {station_id}...")
        observation = get_latest_observation(station_id)
        print("✓ Observation data retrieved")
        
        # STEP 4: Extract data
        print(f"\n[4/6] Extracting weather data...")
        weather_data = extract_weather_data(observation)
        
        print("\n📊 Extracted Weather Data:")
        print("-" * 80)
        print(f"  Station: {weather_data['station_id']}")
        print(f"  Time: {weather_data['timestamp']}")
        print(f"  Description: {weather_data['text_description']}")
        print(f"  Temperature: {weather_data['temperature_c']}°C")
        print(f"  Humidity: {weather_data['relative_humidity']}%")
        print(f"  Wind Speed: {weather_data['wind_speed_kmh']} km/h")
        print(f"  Pressure: {weather_data['barometric_pressure_pa']} Pa")
        
        # STEP 5: Connect to database and create table
        print(f"\n[5/6] Connecting to MS SQL Database...")
        conn = create_db_connection()
        
        print(f"\n[5/6] Creating table if not exists...")
        create_weather_table(conn)
        
        # STEP 6: Insert data
        print(f"\n[6/6] Inserting weather data into database...")
        insert_weather_data(conn, weather_data)
        
        # Verify insertion
        print(f"\n[Verification] Checking inserted data...")
        verify_insertion(conn, station_id)
        
        # Close connection 
        conn.close()
        print("\n" + "=" * 80)
        print("✓ PIPELINE COMPLETED SUCCESSFULLY!")
        print("=" * 80)
        
    except requests.exceptions.RequestException as e:
        print(f"\n✗ API Error: {str(e)}")
    except pyodbc.Error as e:
        print(f"\n✗ Database Error: {str(e)}")
    except Exception as e:
        print(f"\n✗ Unexpected Error: {str(e)}")
        import traceback
        traceback.print_exc()


